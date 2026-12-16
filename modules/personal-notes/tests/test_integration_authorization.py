from datetime import datetime, timedelta, timezone

import pytest

from app.services.authorization import AuthorizationError, AuthorizationLedger


def test_grant_is_asset_and_consumer_scoped_and_revocable(tmp_path):
    ledger = AuthorizationLedger(tmp_path)
    grant = ledger.create_grant(
        asset_id="personal_notes:n1:v1",
        grantee_module="research",
        scope="content",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    assert ledger.authorize(grant["grant_id"], asset_id="personal_notes:n1:v1", consumer_module="research", required_scope="content")["grant_id"] == grant["grant_id"]
    with pytest.raises(AuthorizationError):
        ledger.authorize(grant["grant_id"], asset_id="personal_notes:n1:v1", consumer_module="blog", required_scope="content")
    assert ledger.revoke(grant["grant_id"]) is True
    with pytest.raises(AuthorizationError):
        ledger.authorize(grant["grant_id"], asset_id="personal_notes:n1:v1", consumer_module="research", required_scope="content")
    assert [row["action"] for row in ledger.audit(grant["grant_id"])] == ["grant.created", "grant.used", "grant.denied", "grant.revoked", "grant.denied"]