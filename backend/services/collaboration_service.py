import os
import sys
import uuid
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from models import (
    db, User, ViewSync, Annotation, DiscussionMessage,
    CollaborationSession, Project
)


class UserManager:
    def get_or_create_user(self, username: str, display_name: str = None,
                          email: str = None, avatar_color: str = None) -> User:
        user = User.query.filter_by(username=username).first()

        if not user:
            user = User(
                username=username,
                display_name=display_name or username,
                email=email,
                avatar_color=avatar_color or self._generate_color()
            )
            db.session.add(user)
            db.session.commit()
        else:
            user.last_active = datetime.utcnow()
            db.session.commit()

        return user

    def _generate_color(self) -> str:
        colors = ['#F44336', '#E91E63', '#9C27B0', '#673AB7', '#3F51B5',
                  '#2196F3', '#03A9F4', '#00BCD4', '#009688', '#4CAF50',
                  '#8BC34A', '#CDDC39', '#FFC107', '#FF9800', '#FF5722']
        return colors[hash(datetime.utcnow().isoformat()) % len(colors)]

    def get_user(self, user_id: int) -> Optional[User]:
        return User.query.get(user_id)

    def get_active_users(self, project_id: int = None) -> List[User]:
        query = User.query.order_by(User.last_active.desc())
        return query.all()

    def update_user_activity(self, user_id: int):
        user = User.query.get(user_id)
        if user:
            user.last_active = datetime.utcnow()
            db.session.commit()


class ViewSyncService:
    def __init__(self):
        self.active_views = defaultdict(dict)

    def update_view(self, project_id: int, user_id: int, session_id: str,
                    camera_data: Dict[str, Any]) -> ViewSync:
        view_sync = ViewSync.query.filter_by(
            project_id=project_id,
            user_id=user_id,
            session_id=session_id
        ).first()

        if not view_sync:
            view_sync = ViewSync(
                project_id=project_id,
                user_id=user_id,
                session_id=session_id
            )
            db.session.add(view_sync)

        view_sync.camera_data = camera_data
        view_sync.updated_at = datetime.utcnow()
        db.session.commit()

        self.active_views[project_id][user_id] = camera_data

        return view_sync

    def get_project_views(self, project_id: int) -> List[Dict[str, Any]]:
        views = ViewSync.query.filter_by(project_id=project_id).all()
        result = []

        for v in views:
            if v.user:
                result.append({
                    'user_id': v.user_id,
                    'username': v.user.username,
                    'display_name': v.user.display_name,
                    'avatar_color': v.user.avatar_color,
                    'camera_data': v.camera_data,
                    'is_following': v.is_following,
                    'follow_user_id': v.follow_user_id,
                    'updated_at': v.updated_at.isoformat()
                })

        return result

    def set_follow(self, project_id: int, user_id: int, session_id: str,
                   follow_user_id: int = None) -> bool:
        view_sync = ViewSync.query.filter_by(
            project_id=project_id,
            user_id=user_id,
            session_id=session_id
        ).first()

        if not view_sync:
            view_sync = ViewSync(
                project_id=project_id,
                user_id=user_id,
                session_id=session_id
            )
            db.session.add(view_sync)

        view_sync.is_following = follow_user_id is not None
        view_sync.follow_user_id = follow_user_id
        view_sync.updated_at = datetime.utcnow()
        db.session.commit()

        return True

    def get_following_view(self, project_id: int, user_id: int) -> Optional[Dict[str, Any]]:
        follower = ViewSync.query.filter_by(
            project_id=project_id,
            user_id=user_id
        ).first()

        if not follower or not follower.is_following or not follower.follow_user_id:
            return None

        target = ViewSync.query.filter_by(
            project_id=project_id,
            user_id=follower.follow_user_id
        ).first()

        if target and target.camera_data:
            return {
                'user_id': target.user_id,
                'username': target.user.username if target.user else None,
                'camera_data': target.camera_data
            }

        return None


class AnnotationService:
    def create_annotation(self, project_id: int, user_id: int, content: str,
                          element_id: int = None, position: Dict = None,
                          annotation_type: str = 'comment', is_public: bool = True) -> Annotation:
        annotation = Annotation(
            project_id=project_id,
            user_id=user_id,
            element_id=element_id,
            content=content,
            position=position,
            annotation_type=annotation_type,
            is_public=is_public
        )
        db.session.add(annotation)
        db.session.commit()
        return annotation

    def get_annotations(self, project_id: int, element_id: int = None,
                        include_resolved: bool = False) -> List[Dict[str, Any]]:
        query = Annotation.query.filter_by(project_id=project_id)

        if element_id:
            query = query.filter_by(element_id=element_id)

        if not include_resolved:
            query = query.filter_by(resolved=False)

        annotations = query.order_by(Annotation.created_at.desc()).all()
        result = []

        for a in annotations:
            result.append({
                'id': a.id,
                'content': a.content,
                'annotation_type': a.annotation_type,
                'element_id': a.element_id,
                'position': a.position,
                'is_public': a.is_public,
                'resolved': a.resolved,
                'created_at': a.created_at.isoformat(),
                'user': {
                    'id': a.user.id if a.user else None,
                    'username': a.user.username if a.user else None,
                    'display_name': a.user.display_name if a.user else None,
                    'avatar_color': a.user.avatar_color if a.user else None
                }
            })

        return result

    def resolve_annotation(self, annotation_id: int, user_id: int) -> bool:
        annotation = Annotation.query.get(annotation_id)
        if annotation:
            annotation.resolved = True
            annotation.resolved_at = datetime.utcnow()
            db.session.commit()
            return True
        return False

    def delete_annotation(self, annotation_id: int, user_id: int) -> bool:
        annotation = Annotation.query.get(annotation_id)
        if annotation and annotation.user_id == user_id:
            db.session.delete(annotation)
            db.session.commit()
            return True
        return False


class DiscussionService:
    def add_message(self, project_id: int, user_id: int, content: str,
                    annotation_id: int = None, message_type: str = 'text',
                    metadata: Dict = None) -> DiscussionMessage:
        message = DiscussionMessage(
            project_id=project_id,
            user_id=user_id,
            annotation_id=annotation_id,
            content=content,
            message_type=message_type,
            metadata=metadata
        )
        db.session.add(message)
        db.session.commit()
        return message

    def get_messages(self, project_id: int, annotation_id: int = None,
                     limit: int = 100) -> List[Dict[str, Any]]:
        query = DiscussionMessage.query.filter_by(project_id=project_id)

        if annotation_id:
            query = query.filter_by(annotation_id=annotation_id)

        messages = query.order_by(
            DiscussionMessage.created_at.desc()
        ).limit(limit).all()

        result = []
        for m in reversed(messages):
            result.append({
                'id': m.id,
                'content': m.content,
                'message_type': m.message_type,
                'annotation_id': m.annotation_id,
                'metadata': m.msg_metadata,
                'created_at': m.created_at.isoformat(),
                'user': {
                    'id': m.user.id if m.user else None,
                    'username': m.user.username if m.user else None,
                    'display_name': m.user.display_name if m.user else None,
                    'avatar_color': m.user.avatar_color if m.user else None
                }
            })

        return result


class CollaborationSessionService:
    def create_session(self, project_id: int, host_user_id: int,
                       session_name: str = None) -> CollaborationSession:
        session = CollaborationSession(
            project_id=project_id,
            host_user_id=host_user_id,
            session_name=session_name or f'协作会话 - {datetime.now().strftime("%Y-%m-%d %H:%M")}'
        )
        db.session.add(session)
        db.session.commit()
        return session

    def get_active_sessions(self, project_id: int = None) -> List[CollaborationSession]:
        query = CollaborationSession.query.filter_by(is_active=True)
        if project_id:
            query = query.filter_by(project_id=project_id)
        return query.order_by(CollaborationSession.created_at.desc()).all()

    def end_session(self, session_id: int, user_id: int) -> bool:
        session = CollaborationSession.query.get(session_id)
        if session and session.host_user_id == user_id:
            session.is_active = False
            session.ended_at = datetime.utcnow()
            db.session.commit()
            return True
        return False


class CollaborationMessageHandler:
    def __init__(self):
        self.user_manager = UserManager()
        self.view_sync = ViewSyncService()
        self.annotation_service = AnnotationService()
        self.discussion_service = DiscussionService()

    def handle_message(self, message: Dict[str, Any], user_id: int) -> Dict[str, Any]:
        msg_type = message.get('type')

        handlers = {
            'view_update': self._handle_view_update,
            'annotation_create': self._handle_annotation_create,
            'annotation_resolve': self._handle_annotation_resolve,
            'message_send': self._handle_message_send,
            'follow_user': self._handle_follow_user,
            'get_state': self._handle_get_state
        }

        handler = handlers.get(msg_type)
        if handler:
            try:
                return handler(message, user_id)
            except Exception as e:
                return {'error': str(e), 'type': msg_type}

        return {'error': f'Unknown message type: {msg_type}'}

    def _handle_view_update(self, message: Dict, user_id: int) -> Dict:
        project_id = message.get('project_id')
        session_id = message.get('session_id', str(uuid.uuid4()))
        camera_data = message.get('camera_data')

        if not project_id or not camera_data:
            return {'error': 'Missing project_id or camera_data'}

        self.view_sync.update_view(project_id, user_id, session_id, camera_data)

        return {
            'type': 'view_updated',
            'user_id': user_id,
            'success': True
        }

    def _handle_annotation_create(self, message: Dict, user_id: int) -> Dict:
        project_id = message.get('project_id')
        content = message.get('content')
        element_id = message.get('element_id')
        position = message.get('position')
        annotation_type = message.get('annotation_type', 'comment')

        if not project_id or not content:
            return {'error': 'Missing project_id or content'}

        annotation = self.annotation_service.create_annotation(
            project_id, user_id, content, element_id, position, annotation_type
        )

        return {
            'type': 'annotation_created',
            'annotation_id': annotation.id,
            'success': True
        }

    def _handle_annotation_resolve(self, message: Dict, user_id: int) -> Dict:
        annotation_id = message.get('annotation_id')
        if not annotation_id:
            return {'error': 'Missing annotation_id'}

        success = self.annotation_service.resolve_annotation(annotation_id, user_id)
        return {
            'type': 'annotation_resolved',
            'success': success
        }

    def _handle_message_send(self, message: Dict, user_id: int) -> Dict:
        project_id = message.get('project_id')
        content = message.get('content')
        annotation_id = message.get('annotation_id')

        if not project_id or not content:
            return {'error': 'Missing project_id or content'}

        msg = self.discussion_service.add_message(
            project_id, user_id, content, annotation_id
        )

        return {
            'type': 'message_sent',
            'message_id': msg.id,
            'success': True
        }

    def _handle_follow_user(self, message: Dict, user_id: int) -> Dict:
        project_id = message.get('project_id')
        session_id = message.get('session_id', str(uuid.uuid4()))
        follow_user_id = message.get('follow_user_id')

        if not project_id:
            return {'error': 'Missing project_id'}

        success = self.view_sync.set_follow(
            project_id, user_id, session_id, follow_user_id
        )

        return {
            'type': 'follow_updated',
            'success': success,
            'follow_user_id': follow_user_id
        }

    def _handle_get_state(self, message: Dict, user_id: int) -> Dict:
        project_id = message.get('project_id')
        if not project_id:
            return {'error': 'Missing project_id'}

        return {
            'type': 'state',
            'views': self.view_sync.get_project_views(project_id),
            'annotations': self.annotation_service.get_annotations(project_id),
            'messages': self.discussion_service.get_messages(project_id)
        }
