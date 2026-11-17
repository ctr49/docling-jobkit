# PDF format option factories

The integration branch builds on upstream `f547ec663403833f64347f5870f845e3ae9164df`.
It combines the requirements of jobkit PRs [#272](https://github.com/docling-project/docling-jobkit/pull/272)
and [#274](https://github.com/docling-project/docling-jobkit/pull/274), then adds
distribution-provided format options without referring to any particular addon.
Both PRs were open and unmerged when checked on 2026-11-16.

## Contract

An installed Python distribution registers a callable:

```toml
[project.entry-points."docling_jobkit.pdf_format_options"]
my_extension = "my_package.integration:pdf_format_option"
```

```python
from docling.document_converter import PdfFormatOption
from my_package.pipeline import MyPipeline


def pdf_format_option(request, default):
    # Check an administrator-controlled opt-in, not a request-supplied module.
    if not my_extension_enabled():
        return None
    return PdfFormatOption(
        pipeline_cls=MyPipeline,
        pipeline_options=default.pipeline_options,
        backend=default.backend,
        backend_options=default.backend_options,
    )
```

- Factories are discovered once per manager, only with `allow_external_plugins=True`.
  No extension modules are imported when the flag is false.
- Built-in request parsing, policy validation and backend checks run first.
- Arguments are independent deep copies. Returning `None` declines the request.
- At most one factory may replace an option. Conflicts, invalid results and load
  errors fail explicitly; ordering never silently chooses a winner.
- The return value must be a `PdfFormatOption` (a subclass is allowed). Keep actual
  pipeline/model instances when constructing it: dumping to dictionaries can
  downcast polymorphic options.
- Configuration affecting pipeline execution belongs in serializable Pydantic
  option fields. Do not use hidden mutable globals inside a cached pipeline.
- The cache includes the concrete format-option type and the existing pipeline
  type, backend, backend options, pipeline option type and values.
  The temporary lookup map no longer retains evicted options indefinitely.
- VLM subclasses retain image input through `ImageFormatOption`. Native PDF
  subclasses are PDF-only, matching #274. Standard/custom standard pipelines retain
  the existing PDF/image and office mapping. A provider must not assume PDF-specific
  backends also apply to image input.

## Pipeline policy

`default_pipeline` and `allowed_pipelines` compose with standard, VLM and native
PDF. Invalid/default-excluding allowlists fail at configuration time. Omitted
request fields use the default even on Docling versions predating #4875; explicitly
set standard remains standard. Native PDF requires the threaded docling-parse
backend. Local cache warmup uses the configured default.

This is the Jobkit-side contract. Serve-side environment settings, capability/UI
exposure and multipart parsing still need the coordinated changes in
[Serve #715](https://github.com/docling-project/docling-serve/pull/715) and
[Docling #4875](https://github.com/docling-project/docling/pull/4875). Do not claim
those server settings exist just because the manager supports them.
