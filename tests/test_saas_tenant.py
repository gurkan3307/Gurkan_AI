"""SaaS tenant isolation, quota, consent, deletion, and hub integration tests."""
import json
import sys
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules import saas_tenant  # noqa: E402


def test_tenant_isolation_and_path_traversal_rejection(tmp_path):
    base = tmp_path / "tenant-root"
    first = saas_tenant.tenant_olustur("tenant-one", base_dir=base)
    second = saas_tenant.tenant_olustur("tenant-two", base_dir=base)
    assert first["directory"] != second["directory"]
    Path(first["directory"], "only-one.txt").write_text("tenant one", encoding="utf-8")
    assert not Path(second["directory"], "only-one.txt").exists()

    with pytest.raises(ValueError):
        saas_tenant.tenant_olustur("../outside", base_dir=base)
    assert not (tmp_path / "outside").exists()


@pytest.mark.parametrize(
    "package,credits",
    [("Starter", 100), ("Pro", 1000), ("Kurumsal", 10000)],
)
def test_package_quotas_reject_usage_after_exhaustion(tmp_path, package, credits):
    tenant_id = f"quota-{package.lower()}"
    saas_tenant.tenant_olustur(tenant_id, package, base_dir=tmp_path / "quota-root")
    assert saas_tenant.kota_kontrol(tenant_id, base_dir=tmp_path / "quota-root")["izin_var"] is True
    use = saas_tenant.kullanim_kaydet(tenant_id, credits, base_dir=tmp_path / "quota-root")
    assert use["kalan_kredi"] == 0
    assert saas_tenant.kota_kontrol(tenant_id, base_dir=tmp_path / "quota-root")["izin_var"] is False
    with pytest.raises(saas_tenant.KotaAsildiError):
        saas_tenant.kullanim_kaydet(tenant_id, 1, base_dir=tmp_path / "quota-root")


def test_separate_notice_and_explicit_consent_and_isolated_deletion(tmp_path):
    base = tmp_path / "privacy-root"
    saas_tenant.tenant_olustur("privacy-one", base_dir=base)
    saas_tenant.tenant_olustur("privacy-two", base_dir=base)
    (base / "privacy-one" / "test-data.txt").write_text("temporary data", encoding="utf-8")
    (base / "privacy-two" / "keep.txt").write_text("keep", encoding="utf-8")

    consents = saas_tenant.tenant_rizalarini_guncelle(
        "privacy-one",
        aydinlatma_onaylandi=True,
        acik_riza_onaylandi=False,
        belge_versiyonu="kvkk-v2",
        base_dir=base,
    )
    assert consents["aydinlatma_metni"]["accepted"] is True
    assert consents["acik_riza"]["accepted"] is False
    assert len((base / "privacy-one" / "kvkk_audit.jsonl").read_text(encoding="utf-8").splitlines()) == 2

    result = saas_tenant.tenant_hesabini_imha_et("privacy-one", base_dir=base)
    assert result["account_imha_edildi"] is True
    assert not (base / "privacy-one").exists()
    assert (base / "privacy-two" / "keep.txt").read_text(encoding="utf-8") == "keep"


def test_v80_hub_has_saas_and_kvkk_integration():
    hub_path = ROOT / "gurkan_ai_hub_v8_0.py"
    source = hub_path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(hub_path))
    compile(source, str(hub_path), "exec")
    assert '"🛡️ KVKK & Abonelik Merkezi"' in source
    assert 'st.toggle("🛡️ KVKK PII Maskeleme Aktif", value=True' in source
    assert "saas_tenant.kota_kontrol(active_tenant_id, 1)" in source
    assert "saas_tenant.kullanim_kaydet(active_tenant_id, 1)" in source
    assert "saas_tenant.kredi_iade_et(active_tenant_id, 1)" in source
    assert "Model yanıt veremediği için krediniz iade edildi" in source
    assert 'st.json(result.get("trace", []))' in source
    assert 'st.code(json.dumps(result.get("trace", []), ensure_ascii=False, indent=2)' not in source
    assert "provider_mode=provider_mode" in source
    assert "result = orchestrate(" in source
    assert "Açık Rıza veriyorum (isteğe bağlı, önceden işaretli değildir)." in source
    assert "value=False" in source
    assert "tenant_hesabini_imha_et(active_tenant_id)" in source


def test_credit_refund_restores_only_used_credits(tmp_path):
    base = tmp_path / "refund-root"
    saas_tenant.tenant_olustur("refund-tenant", "Starter", base_dir=base)
    saas_tenant.kullanim_kaydet("refund-tenant", 3, base_dir=base)
    refund = saas_tenant.kredi_iade_et("refund-tenant", base_dir=base)
    assert refund["iade_edilen"] == 1
    assert refund["kalan_kredi"] == 98
    capped = saas_tenant.kredi_iade_et("refund-tenant", 1000, base_dir=base)
    assert capped["iade_edilen"] == 2
    assert capped["kalan_kredi"] == 100
