import uuid

from app.models.dataset import Dataset
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.auth import UserRegisterRequest
from app.services.common import can_access_dataset


def test_public_register_schema_has_no_role_field():
    assert "role" not in UserRegisterRequest.model_fields


def test_multi_tenant_dataset_access_rules():
    owner_id = uuid.uuid4()
    other_id = uuid.uuid4()

    owner = User(id=owner_id, email="a@test.io", full_name="A", hashed_password="x", role=UserRole.ANALYST)
    other = User(id=other_id, email="b@test.io", full_name="B", hashed_password="x", role=UserRole.ANALYST)
    admin = User(id=uuid.uuid4(), email="adm@test.io", full_name="Admin", hashed_password="x", role=UserRole.ADMIN)

    private_ds = Dataset(id=uuid.uuid4(), name="Private", is_demo=False, uploaded_by=owner_id)
    demo_ds = Dataset(id=uuid.uuid4(), name="Demo", is_demo=True, uploaded_by=owner_id)

    assert can_access_dataset(private_ds, owner) is True
    assert can_access_dataset(private_ds, admin) is True
    assert can_access_dataset(private_ds, other) is False

    # Shared demo dataset is visible to everyone
    assert can_access_dataset(demo_ds, other) is True
