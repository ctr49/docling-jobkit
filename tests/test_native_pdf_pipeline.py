import pytest

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import ProcessingPipeline
from docling.datamodel.service.options import ConvertDocumentsOptions
from docling.document_converter import NativePdfFormatOption, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline

from docling_jobkit.convert.manager import (
    DoclingConverterManager,
    DoclingConverterManagerConfig,
)


def test_native_pdf_mapping_and_cache():
    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    option = manager.get_pdf_pipeline_opts(ConvertDocumentsOptions(pipeline="native"))
    assert isinstance(option, NativePdfFormatOption)
    converter = manager.get_converter(option)
    assert set(converter.format_to_options) == {InputFormat.PDF}
    assert converter is manager.get_converter(option)


def test_native_rejects_image_backend():
    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    with pytest.raises(ValueError, match="threaded docling-parse"):
        manager.get_pdf_pipeline_opts(
            ConvertDocumentsOptions(pipeline="native", pdf_backend="pypdfium2")
        )


def test_default_and_allowlist_compose_with_native():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            default_pipeline="native", allowed_pipelines=["native"]
        )
    )
    assert isinstance(
        manager.get_pdf_pipeline_opts(ConvertDocumentsOptions()), NativePdfFormatOption
    )
    with pytest.raises(ValueError, match="not allowed"):
        manager.get_pdf_pipeline_opts(ConvertDocumentsOptions(pipeline="standard"))


@pytest.mark.parametrize(
    "kwargs",
    [
        {"allowed_pipelines": []},
        {"default_pipeline": "asr"},
        {"allowed_pipelines": ["vlm"]},
    ],
)
def test_invalid_pipeline_policy_rejected(kwargs):
    with pytest.raises(ValueError):
        DoclingConverterManagerConfig(**kwargs)


def test_vlm_image_mapping_preserved():
    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    option = manager.get_pdf_pipeline_opts(
        ConvertDocumentsOptions(pipeline=ProcessingPipeline.VLM)
    )
    converter = manager.get_converter(option)
    assert converter.format_to_options[InputFormat.IMAGE].pipeline_cls is VlmPipeline
    assert InputFormat.DOCX in converter.format_to_options


@pytest.mark.asyncio
async def test_warmup_honors_native_default(monkeypatch):
    from docling_jobkit.orchestrators.local.orchestrator import (
        LocalOrchestrator,
        LocalOrchestratorConfig,
    )

    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            default_pipeline="native", allowed_pipelines=["native"]
        )
    )
    option = manager.get_pdf_pipeline_opts(ConvertDocumentsOptions())
    converter = manager.get_converter(option)
    warmed = []
    monkeypatch.setattr(converter, "initialize_pipeline", warmed.append)
    orchestrator = LocalOrchestrator(
        config=LocalOrchestratorConfig(shared_models=True), converter_manager=manager
    )
    await orchestrator.warm_up_caches()
    assert warmed == [InputFormat.PDF]


def test_native_pdf_pipeline_options():
    from docling.backend.docling_parse_backend import (
        ThreadedDoclingParseDocumentBackend,
    )
    from docling.datamodel.pipeline_options import NativePdfPipelineOptions
    from docling.pipeline.native_pdf_pipeline import NativePdfPipeline

    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(
            allow_external_plugins=True,
            enable_remote_services=True,
        )
    )
    request = ConvertDocumentsOptions(
        pipeline=ProcessingPipeline.NATIVE,
        document_timeout=30,
        include_images=True,
        include_page_images=True,
        images_scale=3.0,
    )
    format_option = manager.get_pdf_pipeline_opts(request)

    assert isinstance(format_option, NativePdfFormatOption)
    assert format_option.pipeline_cls is NativePdfPipeline
    assert format_option.backend is ThreadedDoclingParseDocumentBackend
    options = format_option.pipeline_options
    assert isinstance(options, NativePdfPipelineOptions)
    assert options.document_timeout == 30
    assert options.allow_external_plugins is True
    assert options.enable_remote_services is True
    assert options.generate_picture_images is True
    assert options.generate_page_images is True
    assert options.images_scale == 3.0


def test_native_pdf_pipeline_does_not_set_image_scale_without_images():
    from docling.datamodel.pipeline_options import NativePdfPipelineOptions

    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    options = manager.get_pdf_pipeline_opts(
        ConvertDocumentsOptions(
            pipeline=ProcessingPipeline.NATIVE,
            include_images=False,
            include_page_images=False,
            images_scale=3.0,
        )
    ).pipeline_options

    assert options.generate_picture_images is False
    assert options.generate_page_images is False
    assert options.images_scale == NativePdfPipelineOptions().images_scale


def test_native_pdf_format_option_factory():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(allow_external_plugins=True)
    )

    def factory(request, default: PdfFormatOption):
        assert isinstance(default, NativePdfFormatOption)
        default.pipeline_options.document_timeout = 42
        return default

    manager._pdf_format_option_factories = [factory]
    option = manager.get_pdf_pipeline_opts(
        ConvertDocumentsOptions(pipeline=ProcessingPipeline.NATIVE)
    )
    assert isinstance(option, NativePdfFormatOption)
    assert option.pipeline_options.document_timeout == 42
