"""STUB originality heuristic over stored asset hashes."""

import hashlib

from task_queue.stub_support import stub_result


class SimilarityStub:
    job_type = "similarity.check"
    implementation = "stub"

    def check(self, ctx) -> dict:
        ctx.progress(50, "stub similarity: hashing stored files")
        assets = ctx.list_assets()
        if not assets:
            score = None
        else:
            digest = hashlib.sha256("".join(item["sha256"] for item in assets).encode("utf-8")).hexdigest()
            score = round(int(digest[:2], 16) / 255, 4)
        ctx.progress(100, "stub similarity: heuristic ready")
        return stub_result(
            "similarity",
            originality_heuristic=score,
            asset_count=len(assets),
            legal_opinion=False,
            not_legal_advice=True,
        )

    def run(self, ctx) -> dict:
        return self.check(ctx)
