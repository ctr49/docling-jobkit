import subprocess
import sys

from docling.datamodel.service.options import ConvertDocumentsOptions

from docling_jobkit.convert.manager import (
    DoclingConverterManager,
    DoclingConverterManagerConfig,
)


def test_lightweight_ray_models_do_not_import_ray():
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; from docling_jobkit.orchestrators.ray.models import TenantSnapshot; "
            "assert 'ray' not in sys.modules",
        ],
        check=True,
    )


def test_custom_layout_is_default_alias():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            default_layout_preset="configured",
            custom_layout_presets={"configured": {"kind": "docling_layout_default"}},
        )
    )
    assert manager._parse_layout_options(
        ConvertDocumentsOptions()
    ) == manager._parse_layout_options(
        ConvertDocumentsOptions(layout_preset="configured")
    )
    assert manager._parse_layout_options(
        ConvertDocumentsOptions(layout_preset="default")
    ) == manager._parse_layout_options(
        ConvertDocumentsOptions(layout_preset="configured")
    )


def test_default_ocr_preset_does_not_override_explicit_auto():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            default_ocr_preset="remote",
            custom_ocr_presets={
                "remote": {
                    "kind": "kserve_v2_ocr",
                    "url": "http://localhost:8000",
                    "model_name": "ocr",
                }
            },
        )
    )
    assert manager._parse_ocr_options(ConvertDocumentsOptions()).kind == "kserve_v2_ocr"
    assert (
        manager._parse_ocr_options(ConvertDocumentsOptions(ocr_preset="auto")).kind
        == "auto"
    )


def test_picture_threshold_preserves_preset_and_explicit_override():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            custom_picture_description_presets={
                "remote": {
                    "engine_options": {
                        "engine_type": "api",
                        "url": "http://localhost:8000",
                    },
                    "model_spec": {
                        "name": "test",
                        "default_repo_id": "test/model",
                        "prompt": "describe",
                        "response_format": "markdown",
                    },
                    "picture_area_threshold": 0.01,
                }
            },
        )
    )
    for pipeline in ["standard", "vlm"]:
        common = dict(pipeline=pipeline, picture_description_preset="remote")
        option = manager.get_pdf_pipeline_opts(ConvertDocumentsOptions(**common))
        assert (
            option.pipeline_options.picture_description_options.picture_area_threshold
            == 0.01
        )
        option = manager.get_pdf_pipeline_opts(
            ConvertDocumentsOptions(**common, picture_description_area_threshold=0.2)
        )
        assert (
            option.pipeline_options.picture_description_options.picture_area_threshold
            == 0.2
        )


def test_vlm_enrichment_forwarding():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            allow_custom_picture_classification_config=True,
            custom_chart_extraction_presets={
                "remote": {
                    "engine_options": {
                        "engine_type": "api",
                        "url": "http://localhost:8000",
                    },
                    "model_spec": {
                        "name": "test",
                        "default_repo_id": "test/model",
                        "prompt": "describe",
                        "response_format": "markdown",
                    },
                }
            },
        )
    )
    options = manager.get_pdf_pipeline_opts(
        ConvertDocumentsOptions(
            pipeline="vlm",
            do_chart_extraction=True,
            chart_extraction_preset="remote",
            picture_classification_preset="document_figure_classifier_v2",
        )
    ).pipeline_options
    assert options.do_chart_extraction is True
    assert options.chart_extraction_options.engine_options.url.host == "localhost"
