# database/registry.py
# Import all ORM models to register them with Base.metadata.
# This module must be imported once before Base.metadata.create_all() is called.
# Importing models directly (not via module __init__.py) avoids running
# heavy initialisation code (agents, LangGraph graphs, etc.).

import auth.models  # noqa: F401
import core_data_transformation.models  # noqa: F401
import core_data_transformation.models_extended  # noqa: F401
import pdpl_compliance.models  # noqa: F401
import security_audit.models  # noqa: F401
import nlp_interface.models  # noqa: F401
import predictive_analytics.models  # noqa: F401
import ethical_ai.models  # noqa: F401
import interactive_dashboard.models  # noqa: F401
import credit_control_agent.models  # noqa: F401
