#!/usr/bin/env python
"""Interface Streamlit pour l'analyse de données Excel avec CrewAI."""
import os
import sys
import json
import time
import builtins
import tempfile
import threading
from typing import Optional, Tuple, Any

import streamlit as st
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from dotenv import load_dotenv

load_dotenv()

# =============================================================================
# Module-level shared state
# Thread-safe: background thread writes here, Streamlit main thread reads here.
# Do NOT use st.session_state from the background thread — it is not thread-safe.
# =============================================================================
_bridge: Optional["StreamlitHumanInput"] = None
_crew_result: Any = None
_crew_error: Optional[Exception] = None
_crew_running: bool = False
_crew_thread: Optional[threading.Thread] = None
_original_builtin_input = builtins.input  # saved once at import time


# =============================================================================
# HITL bridge
# =============================================================================

class StreamlitHumanInput:
    """Thread-safe bridge: crew thread blocks here until Streamlit submits feedback."""

    def __init__(self):
        self.pending_output: Optional[str] = None
        self.response: Optional[str] = None
        self.event = threading.Event()
        self.waiting: bool = False

    def ask(self, prompt: str) -> str:
        """Called from the crew thread when human input is needed."""
        self.pending_output = str(prompt)
        self.response = None
        self.waiting = True
        self.event.clear()
        self.event.wait()          # blocks the crew thread
        self.waiting = False
        return self.response or ""

    def submit(self, feedback: str) -> None:
        """Called from the Streamlit main thread when the user submits."""
        self.response = feedback
        self.event.set()           # unblocks the crew thread


def _install_patches(bridge: StreamlitHumanInput) -> None:
    """Intercept ALL human-input calls coming from the crew background thread.

    Two layers:
    - builtins.input: catches any raw input() call (works regardless of CrewAI version)
    - CrewAgentExecutorMixin._ask_human_input: CrewAI-specific hook
    """

    def _patched_input(prompt=""):
        # Only intercept calls from the background crew thread
        if threading.current_thread() is not threading.main_thread():
            return bridge.ask(str(prompt))
        return _original_builtin_input(prompt)

    builtins.input = _patched_input

    try:
        from crewai.agents.agent_builder.base_agent_executor_mixin import CrewAgentExecutorMixin
        CrewAgentExecutorMixin._ask_human_input = (  # type: ignore[method-assign]
            lambda self, final_answer: bridge.ask(str(final_answer))
        )
    except Exception:
        pass  # Patch fails gracefully if CrewAI internals changed


def _uninstall_patches() -> None:
    builtins.input = _original_builtin_input


# =============================================================================
# Data loading
# =============================================================================

def load_excel_data(file_path: str, max_rows: int = 50) -> Tuple[list, list, int]:
    df = pd.read_excel(file_path)
    headers = df.columns.tolist()
    total_rows = len(df)
    data = df.head(max_rows).to_dict(orient="records")
    return data, headers, total_rows


# =============================================================================
# Crew thread
# =============================================================================

def _crew_thread_target(temp_path: str, max_rows: int, filename: str, user_context: str) -> None:
    """Run the CrewAI crew. Writes only to module-level globals — never to session_state."""
    global _crew_result, _crew_error, _crew_running

    try:
        from excel_data_analysis_reporting_crew.tools.report_generator import set_input_excel_path
        set_input_excel_path(temp_path)

        data, headers, total_rows = load_excel_data(temp_path, max_rows)

        inputs = {
            "dataset_name": f"{filename} — {total_rows} lignes, échantillon de {len(data)}",
            "excel_data": json.dumps(data, default=str),
            "column_names": json.dumps(headers),
            "row_count": total_rows,
            "sample_size": len(data),
            "column_count": len(headers),
            "input_excel_path": temp_path,
            "user_context": (
                user_context.strip()
                if user_context
                else "Aucun contexte spécifique. Réaliser une analyse exploratoire générale."
            ),
        }

        from excel_data_analysis_reporting_crew.crew import ExcelDataAnalysisReportingCrewAsync
        result = ExcelDataAnalysisReportingCrewAsync().crew().kickoff(inputs=inputs)
        _crew_result = result

    except Exception as exc:
        _crew_error = exc
    finally:
        _crew_running = False
        _uninstall_patches()


def run_analysis(temp_path: str, max_rows: int, filename: str, user_context: str) -> None:
    global _bridge, _crew_result, _crew_error, _crew_running, _crew_thread

    _bridge = StreamlitHumanInput()
    _crew_result = None
    _crew_error = None
    _crew_running = True

    # Reset display state
    st.session_state.analysis_result = None
    st.session_state.excel_report_path = None

    _install_patches(_bridge)

    _crew_thread = threading.Thread(
        target=_crew_thread_target,
        args=(temp_path, max_rows, filename, user_context),
        daemon=True,
    )
    _crew_thread.start()
    st.rerun()


# =============================================================================
# Excel path extraction
# =============================================================================

def _extract_excel_path(result: Any) -> Optional[str]:
    import re
    from excel_data_analysis_reporting_crew.tools.report_generator import get_output_excel_path

    # 1. Most reliable: global set by the tool itself before any LLM reformatting
    path = get_output_excel_path()
    if path and os.path.exists(path):
        return path

    # 2. JSON in the crew result raw field
    try:
        raw = getattr(result, "raw", str(result))
        data = json.loads(str(raw))
        candidate = data.get("excel_report_path", "")
        if candidate and os.path.exists(candidate):
            return candidate
    except (json.JSONDecodeError, AttributeError):
        pass

    # 3. Regex fallback
    raw_str = str(getattr(result, "raw", result))
    for pattern in [r'[^\s"\']+_analysé\.xlsx', r'reports/[^\s"\']+\.xlsx']:
        m = re.search(pattern, raw_str)
        if m and os.path.exists(m.group(0)):
            return m.group(0)

    return None


# =============================================================================
# UI rendering
# =============================================================================

def render_header() -> None:
    st.set_page_config(
        page_title="DataCrew — Analyse Excel IA",
        page_icon="📊",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.title("📊 DataCrew")
    st.subheader("Analyse intelligente de données Excel avec IA multi-agents")
    st.markdown("---")


def render_sidebar() -> int:
    with st.sidebar:
        st.header("⚙️ Configuration")
        max_rows = st.slider(
            "Lignes max à analyser",
            min_value=10,
            max_value=100,
            value=50,
            step=10,
            help="Limite le nombre de lignes envoyées au LLM pour éviter les dépassements de contexte. "
                 "L'analyse statistique utilise le dataset complet.",
        )

        st.markdown("---")
        st.markdown("**Pipeline d'analyse**")

        pipeline = [
            ("📋", "Planification", "L'agent stratège élabore le plan — **vous le validez ici**"),
            ("📈", "Analyse statistique", "Corrélations, tendances, outliers, distributions"),
            ("⚡", "Graphiques (×3 parallèle)", "Métriques · Distribution · Tendances"),
            ("📊", "Rapport Excel", "Assemblage et export du rapport final"),
        ]
        for icon, title, desc in pipeline:
            st.markdown(f"**{icon} {title}**")
            st.caption(desc)

    return max_rows


def init_session_state() -> None:
    for key, default in [
        ("analysis_result", None),
        ("excel_report_path", None),
    ]:
        if key not in st.session_state:
            st.session_state[key] = default


def render_file_upload() -> Tuple[Any, Optional[str]]:
    st.header("📁 1. Chargez votre fichier Excel")
    uploaded_file = st.file_uploader(
        "Choisissez un fichier (.xlsx, .xls)",
        type=["xlsx", "xls"],
        help="Glissez-déposez ou cliquez pour sélectionner un fichier",
    )
    temp_path: Optional[str] = None
    if uploaded_file is not None:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx") as tmp:
            tmp.write(uploaded_file.getvalue())
            temp_path = tmp.name
        st.success(f"✅ Fichier chargé : **{uploaded_file.name}**")
    return uploaded_file, temp_path


def render_data_preview(temp_path: str, max_rows: int) -> Optional[pd.DataFrame]:
    st.header("📋 2. Aperçu des données")
    try:
        df = pd.read_excel(temp_path)
        c1, c2, c3 = st.columns(3)
        c1.metric("Lignes totales", f"{len(df):,}")
        c2.metric("Colonnes", len(df.columns))
        c3.metric("Lignes analysées", min(len(df), max_rows))

        with st.expander("Informations sur les colonnes", expanded=False):
            col_info = pd.DataFrame({
                "Colonne": df.columns,
                "Type": df.dtypes.astype(str).values,
                "Non-nulles": df.count().values,
                "Uniques": [df[col].nunique() for col in df.columns],
            })
            st.dataframe(col_info, use_container_width=True)

        st.caption("Premières lignes")
        st.dataframe(df.head(10), use_container_width=True)
        return df

    except Exception as exc:
        st.error(f"Erreur lors de la lecture du fichier : {exc}")
        return None


def render_analysis_launch(temp_path: str, max_rows: int, filename: str) -> None:
    st.header("🚀 3. Configurer et lancer l'analyse")

    user_context = st.text_area(
        "Contexte et objectifs (optionnel)",
        placeholder=(
            "Ex : Comprendre les facteurs qui influencent les ventes par région. "
            "Y a-t-il des tendances saisonnières ? "
            "Quelles corrélations entre budget marketing et CA ?"
        ),
        height=100,
        key="user_context_input",
    )

    with st.expander("ℹ️ Comment fonctionne le pipeline ?", expanded=False):
        st.markdown("""
        1. **Planification stratégique** — L'agent stratège analyse la structure du dataset
           et élabore un plan d'analyse. **Il vous demandera de valider ce plan directement ici**
           avant de continuer.
        2. **Analyse statistique** — Statistiques descriptives, corrélations, détection d'outliers,
           distributions, tendances.
        3. **Génération de graphiques** (3 agents en parallèle) — Métriques, distributions, tendances.
        4. **Assemblage du rapport** — Enrichissement du fichier Excel original avec 5 feuilles
           d'analyse et des graphiques natifs interactifs.
        """)

    if st.button("⚡ Lancer l'analyse", type="primary"):
        run_analysis(temp_path, max_rows, filename, user_context)


# =============================================================================
# Running state: progress + HITL
# =============================================================================

def render_running_state() -> None:
    """Main dispatcher when the crew is running or just finished."""
    global _crew_running, _crew_result, _crew_error, _bridge, _crew_thread

    thread_alive = _crew_thread is not None and _crew_thread.is_alive()

    # --- Thread finished ---
    if not thread_alive and not _crew_running:
        if _crew_error is not None:
            st.error(f"❌ **Erreur lors de l'analyse** : {_crew_error}")
            st.caption("Vérifiez votre clé API et la validité du fichier Excel.")
            if st.button("🔄 Réessayer"):
                _reset_global_state()
                st.rerun()
            return

        if _crew_result is not None:
            # Move result to session_state (main thread — safe)
            st.session_state.analysis_result = _crew_result
            st.session_state.excel_report_path = _extract_excel_path(_crew_result)
            st.rerun()

    # --- HITL: crew is waiting for human input ---
    if _bridge is not None and _bridge.waiting:
        _render_hitl_panel(_bridge)
        return

    # --- Crew is running, no input needed yet ---
    _render_progress_spinner()
    time.sleep(1)
    st.rerun()


def _render_progress_spinner() -> None:
    st.header("⏳ Analyse en cours...")

    col_info, col_status = st.columns([1, 2])

    with col_info:
        with st.container(border=True):
            st.markdown("**Pipeline**")
            for icon, label in [
                ("📋", "Planification stratégique"),
                ("📈", "Analyse statistique"),
                ("⚡", "Graphiques (×3)"),
                ("📊", "Assemblage du rapport"),
            ]:
                st.markdown(f"{icon} {label}")

    with col_status:
        st.info(
            "**L'analyse IA est en cours.** Cela prend généralement **2 à 5 minutes** "
            "selon la taille de votre dataset et la complexité du plan d'analyse.\n\n"
            "Lors de l'étape de **planification**, l'agent stratège vous présentera son plan "
            "pour validation — **cette page se mettra à jour automatiquement**, "
            "vous n'avez rien à faire pour l'instant."
        )
        st.markdown("*Actualisation automatique...*")


def _render_hitl_panel(bridge: StreamlitHumanInput) -> None:
    """Full-page HITL validation panel shown when the strategy agent waits for input."""

    # --- Header ---
    st.header("📋 Validation du plan d'analyse")
    st.success(
        "**L'agent stratège a élaboré son plan d'analyse et attend votre validation.**  \n"
        "Lisez le plan ci-dessous. Vous pouvez l'approuver tel quel ou demander des ajustements."
    )

    plan_text = bridge.pending_output or ""

    # --- Strategy plan display ---
    with st.container(border=True):
        left, right = st.columns([4, 1])
        with left:
            st.markdown("#### Plan proposé")
        with right:
            st.caption("Par l'agent stratège")

        st.markdown("---")

        if any(marker in plan_text for marker in ["#", "**", "- ", "* ", "1."]):
            st.markdown(plan_text)
        else:
            # Plain text — display in a scrollable block
            st.text_area(
                "Contenu du plan",
                value=plan_text,
                height=300,
                disabled=True,
                label_visibility="collapsed",
            )

    st.markdown("")

    # --- Feedback form ---
    st.markdown("#### Votre décision")

    tab_approve, tab_modify = st.tabs(["✅ Approuver tel quel", "✏️ Demander des modifications"])

    with tab_approve:
        st.markdown(
            "Cliquez sur **Valider** pour approuver le plan et lancer l'analyse statistique."
        )
        if st.button("✅ Valider le plan", type="primary", key="approve_btn"):
            bridge.submit("")
            st.rerun()

    with tab_modify:
        st.markdown(
            "Décrivez les ajustements souhaités. L'agent intégrera vos retours avant de continuer."
        )
        with st.form("hitl_modify_form", clear_on_submit=True):
            feedback = st.text_area(
                "Vos ajustements",
                placeholder=(
                    "Ex :\n"
                    "• Ajouter une analyse de segmentation par région\n"
                    "• Supprimer l'analyse des corrélations\n"
                    "• Focaliser sur les tendances temporelles mensuelles\n"
                    "• Exclure la colonne 'ID' de l'analyse"
                ),
                height=150,
            )
            submitted = st.form_submit_button(
                "📤 Envoyer les modifications", type="primary"
            )
            if submitted:
                if feedback.strip():
                    bridge.submit(feedback)
                    st.rerun()
                else:
                    st.warning("Décrivez vos ajustements ou utilisez l'onglet 'Approuver tel quel'.")

    # Poll: rerun after a short delay so we detect if the bridge state changes
    time.sleep(0.5)
    st.rerun()


# =============================================================================
# Results
# =============================================================================

def render_results() -> None:
    if st.session_state.get("analysis_result") is None:
        return

    st.header("📊 4. Résultats")
    excel_path = st.session_state.get("excel_report_path")
    st.success("🎉 **Rapport Excel généré avec succès !**")

    if excel_path and os.path.exists(excel_path):
        col_dl, col_info = st.columns([2, 3])

        with col_dl:
            with open(excel_path, "rb") as f:
                excel_bytes = f.read()
            st.download_button(
                label="📥 Télécharger le rapport Excel",
                data=excel_bytes,
                file_name=os.path.basename(excel_path),
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary",
                use_container_width=True,
            )

        with col_info:
            st.info(f"**Fichier :** `{os.path.basename(excel_path)}`")

        st.markdown("#### Contenu du rapport")
        cols = st.columns(5)
        sheets = [
            ("📄", "Résumé Exécutif", "Vue d'ensemble, KPIs clés, résumé narratif"),
            ("📈", "Analyse Statistique", "Métriques, distributions, corrélations"),
            ("💡", "Insights Clés", "Conclusions et découvertes principales"),
            ("📊", "Graphiques", "Visualisations Excel interactives"),
            ("✅", "Recommandations", "Actions prioritaires et plan"),
        ]
        for col, (icon, name, desc) in zip(cols, sheets):
            with col:
                with st.container(border=True):
                    st.markdown(f"**{icon}**  \n**{name}**")
                    st.caption(desc)

    else:
        result = st.session_state.analysis_result
        with st.expander("Résultat brut de l'analyse"):
            st.text(str(getattr(result, "raw", result)))

    st.markdown("---")
    if st.button("🔄 Nouvelle analyse", type="secondary"):
        _reset_global_state()
        st.session_state.analysis_result = None
        st.session_state.excel_report_path = None
        st.rerun()


def _reset_global_state() -> None:
    global _bridge, _crew_result, _crew_error, _crew_running, _crew_thread
    _bridge = None
    _crew_result = None
    _crew_error = None
    _crew_running = False
    _crew_thread = None


# =============================================================================
# Main
# =============================================================================

def main() -> None:
    render_header()
    init_session_state()
    max_rows = render_sidebar()

    uploaded_file, temp_path = render_file_upload()

    if uploaded_file is None or temp_path is None:
        st.markdown("---")
        st.info("👆 Déposez un fichier Excel ci-dessus pour commencer.")
        return

    st.markdown("---")
    render_data_preview(temp_path, max_rows)
    st.markdown("---")

    thread_alive = _crew_thread is not None and _crew_thread.is_alive()

    if _crew_running or thread_alive:
        # Crew is running — show progress / HITL
        render_running_state()
    elif st.session_state.get("analysis_result") is not None:
        # Done — show results
        render_results()
    else:
        # Idle — show launch section
        render_analysis_launch(temp_path, max_rows, uploaded_file.name)


if __name__ == "__main__":
    main()
