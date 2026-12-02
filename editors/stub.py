"""STUB workers that persist editor JSON and return a labeled result."""

from task_queue.stub_support import stub_result


class _EditorStub:
    implementation = "stub"
    kind = ""
    job_type = ""

    def apply(self, ctx, document: dict) -> dict:
        ctx.progress(30, f"stub editors.{self.kind}: saving document")
        document = dict(document)
        document["stub"] = True
        document_id = ctx.save_editor_document(self.kind, document)
        ctx.progress(100, f"stub editors.{self.kind}: saved")
        return stub_result("editors", kind=self.kind, document_id=document_id)

    def run(self, ctx) -> dict:
        document = ctx.payload.get("document")
        if not isinstance(document, dict):
            raise ValueError("document must be an object")
        return self.apply(ctx, document)


class Editor3DStub(_EditorStub):
    kind = "3d"
    job_type = "editor.3d"


class EditorTextureStub(_EditorStub):
    kind = "texture"
    job_type = "editor.texture"


class EditorMaterialStub(_EditorStub):
    kind = "material"
    job_type = "editor.material"
