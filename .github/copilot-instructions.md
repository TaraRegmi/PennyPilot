# Copilot Instructions for PennyPilot

This guide enables AI coding agents to be immediately productive in the PennyPilot codebase. It documents essential architecture, workflows, and conventions specific to this project.

## Project Overview
- **Architecture:** Review the main source directories for core logic, service boundaries, and data flows. Identify major components and their responsibilities before making changes.
- **External Dependencies:** The project uses Python virtual environments (`.venv`) and may include third-party packages. Check `requirements.txt` or `pyproject.toml` for dependencies.
- **Data Files:** Some test data (e.g., ORC/JSON) is sourced from external repositories (see `pyarrow/tests/data/orc/README.md`).

## Developer Workflows
- **Environment Setup:** Always activate the Python virtual environment before running or testing code:
  ```zsh
  source .venv/bin/activate
  ```
- **Build & Test:** Use standard Python tools (`pytest`, `unittest`, or project-specific scripts) for running tests. If custom commands exist, document them in this file.
- **Debugging:** Prefer VS Code's built-in debugger for Python. If using custom debug configurations, reference the relevant files (e.g., `.vscode/launch.json`).

## Conventions & Patterns
- **File Organization:** Follow the existing directory structure for placing new modules, tests, and data files. Review any README files in subdirectories for local conventions.
- **Agent Integration:** If working with agent-based systems (see ADK agent builder references), use YAML configuration files and Python classes as described in the ADK documentation. Validate YAML files before use.
- **Backups:** When overwriting files, create backups if not handled automatically by tools.

## Integration Points
- **ADK Agents:** For agent-based workflows, refer to the ADK agent builder documentation (`google/adk/cli/built_in_agents/README.md`). Use provided Python APIs and YAML schemas for agent creation and management.
- **Data Sources:** Test data may be linked to external repositories. Ensure data files are up-to-date and compatible with current code.

## Examples
- **Creating a new agent:**
  ```python
  agent = AgentBuilderAssistant.create_agent(schema_mode="embedded")
  ```
- **Running the ADK web interface:**
  ```zsh
  adk web src/google/adk/agent_builder_assistant
  ```

## Key Files & Directories
- `.venv/` — Python virtual environment
- `requirements.txt` / `pyproject.toml` — Dependency management
- `google/adk/cli/built_in_agents/README.md` — Agent builder documentation
- `pyarrow/tests/data/orc/README.md` — Data file provenance

---

**Feedback:** If any section is unclear or missing, please specify what needs improvement or additional detail.
