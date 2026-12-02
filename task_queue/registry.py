"""Worker registry. Every catalog job type has exactly one worker."""

from auto_studio.report import AutoStudioReportStub
from blender_worker.stub import BlenderWorkerStub
from charm_editor.stub import CharmEditorStub
from collection_library.stub import CollectionSummarizerStub
from concept_generator.stub import ConceptGeneratorStub, ConceptNamesStub, ConceptScoreStub
from diagnostics.stub import DiagnosticsStub
from editors.stub import Editor3DStub, EditorMaterialStub, EditorTextureStub
from image_generation.stub import ImageGeneratorStub
from material_engine.stub import MaterialEngineStub
from render_studio.stub import RenderStudioStub
from similarity.stub import SimilarityStub
from sticker_editor.stub import StickerEditorStub
from task_queue.catalog import JOB_TYPES
from texture_pipeline.stub import TexturePipelineStub, TextureUvStub
from workshop_export.stub import WorkshopCheckStub, WorkshopExporterStub


def build_registry() -> dict:
    workers = [
        ConceptGeneratorStub(),
        ConceptNamesStub(),
        ConceptScoreStub(),
        ImageGeneratorStub(),
        TexturePipelineStub(),
        TextureUvStub(),
        MaterialEngineStub(),
        Editor3DStub(),
        EditorTextureStub(),
        EditorMaterialStub(),
        CharmEditorStub(),
        StickerEditorStub(),
        CollectionSummarizerStub(),
        RenderStudioStub(),
        WorkshopExporterStub(),
        WorkshopCheckStub(),
        AutoStudioReportStub(),
        SimilarityStub(),
        BlenderWorkerStub(),
        DiagnosticsStub(),
    ]
    registry = {}
    for worker in workers:
        if worker.job_type in registry:
            raise RuntimeError(f"duplicate worker for {worker.job_type}")
        registry[worker.job_type] = worker
    missing = JOB_TYPES.symmetric_difference(registry)
    if missing:
        raise RuntimeError(f"worker registry does not match catalog: {sorted(missing)}")
    return registry
