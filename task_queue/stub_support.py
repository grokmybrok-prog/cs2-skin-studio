"""Helpers for labeled stub workers.

Stub output must stay obviously synthetic. It is not a CS2 skin and it is not a Valve asset.
"""

TEST_RESOURCE_LABEL = (
    "TEST RESOURCE — not a real CS2 skin, not a Valve asset, and not for injection into CS2"
)


def staged(ctx, module: str) -> None:
    ctx.progress(15, f"stub {module}: accepted")
    ctx.progress(55, f"stub {module}: working on labeled test data")
    ctx.progress(90, f"stub {module}: finalizing")


def stub_result(module: str, **extra) -> dict:
    payload = {
        "stub": True,
        "implementation": "stub",
        "module": module,
        "label": TEST_RESOURCE_LABEL,
        "game_asset_used": False,
        "vac_interaction": False,
        "game_injection": False,
    }
    payload.update(extra)
    return payload
