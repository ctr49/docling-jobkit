from types import SimpleNamespace

import pytest

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import ProcessingPipeline
from docling.datamodel.service.options import ConvertDocumentsOptions
from docling.document_converter import NativePdfFormatOption, PdfFormatOption
from docling.pipeline.vlm_pipeline import VlmPipeline

from docling_jobkit.convert import pdf_format_options
from docling_jobkit.convert.manager import (
    DoclingConverterManager,
    DoclingConverterManagerConfig,
    _hash_pdf_format_option,
)


class CustomPdfFormatOption(PdfFormatOption):
    variant: str = "custom"


def test_disabled_plugins_are_not_discovered(monkeypatch):
    def unexpected(**kwargs):
        pytest.fail("disabled extension code was inspected")

    monkeypatch.setattr(pdf_format_options, "entry_points", unexpected)
    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    assert (
        type(manager.get_pdf_pipeline_opts(ConvertDocumentsOptions()))
        is PdfFormatOption
    )


def test_entry_point_factory_discovered_once_and_cached(monkeypatch):
    loaded = []

    def factory(request, default):
        return CustomPdfFormatOption(
            pipeline_cls=default.pipeline_cls,
            pipeline_options=default.pipeline_options,
            backend=default.backend,
            backend_options=default.backend_options,
        )

    monkeypatch.setattr(
        pdf_format_options,
        "entry_points",
        lambda **kwargs: [
            SimpleNamespace(name="custom", load=lambda: loaded.append(1) or factory)
        ],
    )
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(allow_external_plugins=True)
    )
    first = manager.get_pdf_pipeline_opts(ConvertDocumentsOptions())
    second = manager.get_pdf_pipeline_opts(ConvertDocumentsOptions())
    assert isinstance(first, CustomPdfFormatOption)
    assert loaded == [1]
    assert manager.get_converter(first) is manager.get_converter(second)
    assert manager.get_converter(first) is not manager.get_converter(PdfFormatOption())


def test_class_identity_is_part_of_hash():
    class AnotherOption(PdfFormatOption):
        pass

    assert _hash_pdf_format_option(AnotherOption()) != _hash_pdf_format_option(
        PdfFormatOption()
    )


def test_declining_factory_cannot_mutate_default():
    manager = DoclingConverterManager(DoclingConverterManagerConfig())

    def decline(request, default):
        request.do_ocr = False
        default.pipeline_options.do_ocr = False
        return None

    manager._pdf_format_option_factories = [decline]
    request = ConvertDocumentsOptions()
    option = manager.get_pdf_pipeline_opts(request)
    assert request.do_ocr
    assert option.pipeline_options.do_ocr


@pytest.mark.parametrize("value", ["bad", 1])
def test_invalid_factory_result_rejected(value):
    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    manager._pdf_format_option_factories = [lambda *_: value]
    with pytest.raises(TypeError, match="must return"):
        manager.get_pdf_pipeline_opts(ConvertDocumentsOptions())


def test_conflicting_factories_rejected():
    manager = DoclingConverterManager(DoclingConverterManagerConfig())
    manager._pdf_format_option_factories = [lambda _, default: default] * 2
    with pytest.raises(ValueError, match="Multiple"):
        manager.get_pdf_pipeline_opts(ConvertDocumentsOptions())


def test_duplicate_entry_point_names_rejected(monkeypatch):
    ep = SimpleNamespace(name="same", load=lambda: lambda *_: None)
    monkeypatch.setattr(pdf_format_options, "entry_points", lambda **_: [ep, ep])
    with pytest.raises(ValueError, match="Duplicate"):
        pdf_format_options.load_pdf_format_option_factories()


def test_broken_entry_point_fails_loudly(monkeypatch):
    monkeypatch.setattr(
        pdf_format_options,
        "entry_points",
        lambda **_: [SimpleNamespace(name="broken", load=lambda: 5)],
    )
    with pytest.raises(TypeError, match="not callable"):
        pdf_format_options.load_pdf_format_option_factories()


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


def test_converter_lookup_does_not_retain_evicted_options():
    manager = DoclingConverterManager(
        DoclingConverterManagerConfig(options_cache_size=1)
    )
    for timeout in range(1, 10):
        option = manager.get_pdf_pipeline_opts(
            ConvertDocumentsOptions(document_timeout=timeout)
        )
        manager.get_converter(option)
    assert manager._options_map == {}
    assert manager._get_converter_from_hash.cache_info().currsize == 1
