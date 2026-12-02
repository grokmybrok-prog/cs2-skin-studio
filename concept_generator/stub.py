"""STUB worker for concept.generate."""

from task_queue.stub_support import TEST_RESOURCE_LABEL, stub_result


class ConceptGeneratorStub:
    job_type = "concept.generate"
    implementation = "stub"

    def generate(self, ctx, prompt: str, style: str | None, palette: list[str]) -> dict:
        ctx.progress(25, "stub concept_generator: reading prompt")
        title = f"Test concept: {prompt[:48]}"
        concept_id = ctx.save_concept(
            {
                "title": title,
                "title_en": "Test Finish",
                "title_ru": "Тестовая раскраска",
                "prompt": prompt,
                "idea": TEST_RESOURCE_LABEL,
                "negative_prompt": "photoreal weapon render presented as a finished skin",
                "style": style,
                "palette": palette,
                "notes": TEST_RESOURCE_LABEL,
                "workshop_description_en": TEST_RESOURCE_LABEL,
                "workshop_description_ru": "Тестовый ресурс. Это не скин CS2 и не материал Valve.",
                "recommendations": "Replace the concept stub before treating this as a design.",
                "wear": "not simulated",
                "reflection": "flat test color",
                "placement": {"body": "solid test color"},
                "element_prompts": ["flat test swatch"],
                "weapon_label": ctx.payload.get("weapon_label"),
                "test_resource": True,
                "attributes": {"implementation": "stub"},
            }
        )
        ctx.progress(100, "stub concept_generator: stored test concept")
        return stub_result("concept_generator", concept_id=concept_id, title=title)

    def run(self, ctx) -> dict:
        prompt = str(ctx.payload.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")
        return self.generate(ctx, prompt, ctx.payload.get("style"), list(ctx.payload.get("palette") or []))


class ConceptNamesStub:
    """STUB. Writes labeled test titles. It does not call a language model."""

    job_type = "concept.names"
    implementation = "stub"

    def run(self, ctx) -> dict:
        prompt = str(ctx.payload.get("prompt") or "test").strip() or "test"
        ctx.progress(40, "stub concept_generator: test titles")
        concept_id = ctx.save_concept(
            {
                "title": "Тестовое название",
                "title_en": "Test Finish",
                "title_ru": "Тестовое название",
                "prompt": prompt,
                "notes": TEST_RESOURCE_LABEL,
                "test_resource": True,
                "attributes": {"implementation": "stub", "part": "names"},
            }
        )
        ctx.progress(100, "stub concept_generator: titles stored")
        return stub_result(
            "concept_generator",
            concept_id=concept_id,
            title_en="Test Finish",
            title_ru="Тестовое название",
        )


class ConceptScoreStub:
    """STUB scores. Zero means 'not evaluated', not a Valve acceptance chance."""

    job_type = "concept.score"
    implementation = "stub"
    criteria = (
        "originality",
        "appeal",
        "readability",
        "palette",
        "composition",
        "in_game_visibility",
        "uv_quality",
        "technical_readiness",
        "similarity",
    )

    def run(self, ctx) -> dict:
        ctx.progress(50, "stub concept_generator: refusing a fake score")
        scores = {name: 0 for name in self.criteria}
        ctx.progress(100, "stub concept_generator: score is not an evaluation")
        return stub_result(
            "concept_generator",
            scores=scores,
            scale="0-100",
            explanation="Stub score. The design was not evaluated. This is not a probability of Valve acceptance.",
            valve_acceptance_probability=False,
        )
