import pandas as pd
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.exc import InvalidRequestError, PendingRollbackError

from ..models import Dashboard, DashboardComponent
from ..schemas import DashboardCreate, DashboardUpdate
from utils.logger import logger
from utils.json_utils import json_extractor

class DashboardManagementService:
    def __init__(self, db: Session):
        self.db = db

    def _get_user_id(self, user: Any) -> str:
        """Extract user ID from User object or string consistently"""
        if hasattr(user, 'id'):
            return str(user.id)
        elif isinstance(user, str):
            return user
        else:
            try:
                return str(user.id)
            except AttributeError:
                return str(user)

    def create_dashboard_record(self, dashboard_data: Dict[str, Any]) -> Dashboard:
        """Create dashboard record in database with proper error handling"""
        try:
            # Ensure serialization is safe
            serialized_analysis_results = json_extractor.make_data_serializable(dashboard_data["analysis_results"])
            serialized_layout_config = json_extractor.make_data_serializable(dashboard_data["layout_config"])
            serialized_data_filters = json_extractor.make_data_serializable(dashboard_data["data_filters"])
        
            dashboard = Dashboard(
                name=dashboard_data["name"],
                description=dashboard_data["description"],
                layout_config=serialized_layout_config,
                data_filters=serialized_data_filters,
                analysis_results=serialized_analysis_results,
                created_by=dashboard_data["created_by"],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            # SAFEGUARD: Check if session is already in a bad state before adding
            try:
                self.db.add(dashboard)
                self.db.commit()
                self.db.refresh(dashboard)
            except (PendingRollbackError, InvalidRequestError):
                logger.warning("Session was in an aborted state. Rolling back and retrying dashboard creation.")
                self.db.rollback()
                # Retry adding to a clean session
                self.db.add(dashboard)
                self.db.commit()
                self.db.refresh(dashboard)
            
            logger.info(f"Dashboard record created: ID={dashboard.id}, Name={dashboard.name}")
            return dashboard
            
        except Exception as e:
            logger.error(f"Failed to create dashboard record: {e}")
            self.db.rollback()
            raise

    def get_dashboards(self, current_user: Any, skip: int = 0, limit: int = 20, search: Optional[str] = None) -> tuple[List[Dashboard], int]:
        """Get user dashboards with pagination"""
        try:
            user_id = self._get_user_id(current_user)
            logger.info(f"Fetching dashboards for user: {user_id}")
            
            query = self.db.query(Dashboard).filter(Dashboard.created_by == user_id)
            
            if search:
                query = query.filter(Dashboard.name.ilike(f"%{search}%"))
            
            total = query.count()
            dashboards = query.order_by(Dashboard.created_at.desc()).offset(skip).limit(limit).all()
            
            logger.info(f"Found {total} dashboards for user {user_id}")
            return dashboards, total
            
        except Exception as e:
            logger.error(f"Error fetching dashboards: {e}")
            return [], 0

    def get_dashboard_by_id(self, dashboard_id: int, current_user: Any) -> Optional[Dashboard]:
        """Get dashboard by ID"""
        try:
            user_id = self._get_user_id(current_user)
            logger.info(f"Fetching dashboard {dashboard_id} for user: {user_id}")
            
            dashboard = self.db.query(Dashboard).filter(
                Dashboard.id == dashboard_id,
                Dashboard.created_by == user_id
            ).first()
            
            return dashboard
            
        except Exception as e:
            logger.error(f"Error fetching dashboard {dashboard_id}: {e}")
            return None
        
    def get_dashboard_components(self, dashboard_id: int, user: Any) -> Optional[List[DashboardComponent]]:
        """Get all components for a specific dashboard"""
        user_id = self._get_user_id(user)
        
        dashboard = self.get_dashboard_by_id(dashboard_id, user_id)
        if not dashboard:
            return None
            
        return self.db.query(DashboardComponent).filter(
            DashboardComponent.dashboard_id == dashboard_id
        ).all()

    def create_dashboard(self, dashboard: DashboardCreate, current_user: Any) -> Dashboard:
        """Create a new dashboard manually"""
        try:
            user_id = self._get_user_id(current_user)
            
            db_dashboard = Dashboard(
                name=dashboard.name,
                description=dashboard.description,
                layout_config=dashboard.layout_config,
                data_filters=dashboard.data_filters or {},
                created_by=user_id,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            self.db.add(db_dashboard)
            self.db.commit()
            self.db.refresh(db_dashboard)
            
            logger.info(f"Manual dashboard created: ID={db_dashboard.id}")
            return db_dashboard
            
        except Exception as e:
            logger.error(f"Error creating manual dashboard: {e}")
            self.db.rollback()
            raise

    def update_dashboard(self, dashboard_id: int, dashboard: DashboardUpdate, current_user: Any) -> Optional[Dashboard]:
        """Update dashboard"""
        try:
            user_id = self._get_user_id(current_user)
            
            db_dashboard = self.get_dashboard_by_id(dashboard_id, user_id)
            if not db_dashboard:
                return None
            
            update_data = dashboard.dict(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_dashboard, field, value)
            
            db_dashboard.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(db_dashboard)
            
            return db_dashboard
            
        except Exception as e:
            logger.error(f"Error updating dashboard {dashboard_id}: {e}")
            self.db.rollback()
            return None

    def delete_dashboard(self, dashboard_id: int, current_user: Any) -> bool:
        """Delete dashboard"""
        try:
            user_id = self._get_user_id(current_user)
            
            dashboard = self.get_dashboard_by_id(dashboard_id, user_id)
            if not dashboard:
                return False
            
            self.db.delete(dashboard)
            self.db.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error deleting dashboard {dashboard_id}: {e}")
            self.db.rollback()
            return False
    
    def get_user_dashboards(self, user: Any) -> List[Dashboard]:
        """Get all dashboards for a user"""
        user_id = self._get_user_id(user)
        
        return self.db.query(Dashboard).filter(
            Dashboard.created_by == user_id
        ).order_by(Dashboard.created_at.desc()).all()

    def get_dashboard_with_components(self, dashboard_id: int, user: Any) -> Optional[Dashboard]:
        """Get dashboard with all components"""
        user_id = self._get_user_id(user)

        return self.db.query(Dashboard).filter(
            Dashboard.id == dashboard_id,
            Dashboard.created_by == user_id
        ).first()

    # --- Component-Level CRUD ---

    def get_component_by_id(self, component_id: int, user: Any) -> Optional[DashboardComponent]:
        """Get a single component, verifying ownership via parent dashboard"""
        user_id = self._get_user_id(user)
        component = self.db.query(DashboardComponent).filter(
            DashboardComponent.id == component_id
        ).first()

        if not component:
            return None

        dashboard = self.db.query(Dashboard).filter(
            Dashboard.id == component.dashboard_id,
            Dashboard.created_by == user_id
        ).first()

        if not dashboard:
            return None

        return component

    def update_component(self, component_id: int, user: Any, update_data: Dict[str, Any]) -> Optional[DashboardComponent]:
        """Partial update a component with JSON merge for nested fields"""
        try:
            component = self.get_component_by_id(component_id, user)
            if not component:
                return None

            # Direct top-level fields
            direct_fields = {'title', 'component_type'}
            for field in direct_fields:
                if field in update_data:
                    setattr(component, field, update_data[field])

            # Merge into visualization_config
            config_updates = {}
            config_keys = {
                'colors', 'show_legend', 'show_data_labels', 'orientation',
                'x_column', 'y_column', 'aggregation', 'sort_by', 'sort_order', 'limit'
            }
            for key in config_keys:
                if key in update_data:
                    config_updates[key] = update_data[key]

            if config_updates:
                current_config = dict(component.visualization_config or {})
                current_config.update(config_updates)
                component.visualization_config = current_config

            # Merge into data_source for filter_sql
            if 'filter_sql' in update_data:
                current_ds = dict(component.data_source or {})
                current_ds['filter_sql'] = update_data['filter_sql']
                component.data_source = current_ds

            component.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(component)

            logger.info(f"Component {component_id} updated successfully")
            return component

        except Exception as e:
            logger.error(f"Failed to update component {component_id}: {e}")
            self.db.rollback()
            return None

    def update_component_position(self, component_id: int, user: Any, position: Dict[str, Any]) -> Optional[DashboardComponent]:
        """Lightweight position-only update"""
        try:
            component = self.get_component_by_id(component_id, user)
            if not component:
                return None

            component.position = position
            component.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(component)

            return component

        except Exception as e:
            logger.error(f"Failed to update component position {component_id}: {e}")
            self.db.rollback()
            return None

    def delete_component(self, component_id: int, user: Any) -> bool:
        """Delete a single component"""
        try:
            component = self.get_component_by_id(component_id, user)
            if not component:
                return False

            self.db.delete(component)
            self.db.commit()

            logger.info(f"Component {component_id} deleted successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to delete component {component_id}: {e}")
            self.db.rollback()
            return False

    def batch_update_positions(self, dashboard_id: int, user: Any, updates: List[Dict[str, Any]]) -> bool:
        """Batch update positions for multiple components in one transaction"""
        try:
            user_id = self._get_user_id(user)

            # Verify dashboard ownership
            dashboard = self.get_dashboard_by_id(dashboard_id, user_id)
            if not dashboard:
                return False

            for item in updates:
                comp_id = item.get("component_id")
                position = item.get("position")
                if not comp_id or not position:
                    continue

                component = self.db.query(DashboardComponent).filter(
                    DashboardComponent.id == comp_id,
                    DashboardComponent.dashboard_id == dashboard_id
                ).first()

                if component:
                    component.position = position
                    component.updated_at = datetime.utcnow()

            self.db.commit()
            logger.info(f"Batch position update: {len(updates)} components for dashboard {dashboard_id}")
            return True

        except Exception as e:
            logger.error(f"Batch position update failed for dashboard {dashboard_id}: {e}")
            self.db.rollback()
            return False

    def save_layout(self, dashboard_id: int, user: Any, components: List[Dict[str, Any]]) -> bool:
        """Save full layout (order + sizes) for all components of a dashboard.

        Each item in `components` has: component_id, order, layout_size.
        Merges order and layout_size into each component's position JSON,
        both on the DashboardComponent rows AND inside Dashboard.layout_config
        so the frontend reads consistent data on next load.
        """
        try:
            user_id = self._get_user_id(user)

            dashboard = self.get_dashboard_by_id(dashboard_id, user_id)
            if not dashboard:
                return False

            # Build a lookup of the updates keyed by component_id
            updates_by_id = {}
            for item in components:
                comp_id = item.get("component_id")
                if comp_id is None:
                    continue
                updates_by_id[comp_id] = item

                # Update the DashboardComponent row
                component = self.db.query(DashboardComponent).filter(
                    DashboardComponent.id == comp_id,
                    DashboardComponent.dashboard_id == dashboard_id
                ).first()

                if not component:
                    continue

                current_pos = dict(component.position or {})
                current_pos["order"] = item.get("order", 0)
                current_pos["layout_size"] = item.get("layout_size", "sm")
                component.position = current_pos
                component.updated_at = datetime.utcnow()

            # Also sync positions into dashboard.layout_config.components
            # so the frontend reads consistent data on next load
            layout_config = dict(dashboard.layout_config or {})
            lc_components = layout_config.get("components", [])
            for lc_comp in lc_components:
                lc_id = lc_comp.get("component_id")
                if lc_id in updates_by_id:
                    pos = lc_comp.get("position") or {}
                    pos["order"] = updates_by_id[lc_id].get("order", 0)
                    pos["layout_size"] = updates_by_id[lc_id].get("layout_size", "sm")
                    lc_comp["position"] = pos
            layout_config["components"] = lc_components
            dashboard.layout_config = layout_config

            dashboard.updated_at = datetime.utcnow()
            self.db.commit()

            logger.info(f"Layout saved for dashboard {dashboard_id}: {len(components)} components")
            return True

        except Exception as e:
            logger.error(f"Save layout failed for dashboard {dashboard_id}: {e}")
            self.db.rollback()
            return False