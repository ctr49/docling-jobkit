# Proposed upstream contribution (not submitted)

## Main PR

**Title:** `feat(convert): support opt-in PDF format option factories`

Allow installed Python packages to provide PDF format options through the
`docling_jobkit.pdf_format_options` entry-point group, using the existing
`allow_external_plugins` security boundary. No distribution-specific package names
or monkey-patches are needed in the conversion manager.

The manager resolves a request normally, then lets a single matching provider
replace its option. Providers receive copies; declining preserves the original.
Duplicate registrations, overlapping providers and invalid return types fail
explicitly. Cache keys distinguish concrete format-option subclasses, preserving
their extra fields. Converter format mappings remain correct for native PDF and
VLM/image pipelines.

**Related work:** #272 (pipeline policy), #273/#274 (native PDF).
Do not supersede those PRs: agree on their common base with the maintainers, land
their functionality first or stack this PR on their merged result. This local
integration branch resolves their shared dispatch/policy requirements together.

**Compatibility:** No effect with external plugins disabled or no matching
provider. No new dependency, no request-selected imports, no automatic fallback
when an installed plugin is broken.

**Tests:** `tests/test_pdf_format_options.py`: disabled imports, discovery lifetime,
subclasses, caching, copy isolation, conflicts, invalid providers, native-only
mapping, VLM image mapping, allowlists and warmup.

## Separate corrective contributions

The integration branch also contains independently testable fixes which should
not be bundled into the interface PR merely because the distribution needs them:

1. Resolve configured custom layout defaults through the same registry entry as
   named presets; honor configured OCR defaults without hijacking explicit auto.
2. Do not overwrite a picture-description preset's threshold unless supplied.
3. Forward VLM chart extraction and picture-classification options, and the
   external-plugin permission, consistently.
4. Do not require optional Ray runtime imports when importing lightweight Ray
   configuration/models (needed by Serve's metrics module in a slim deployment).
5. Bound the converter option lookup lifetime to the LRU construction operation.
6. Replace the removed private Pandas `DataFrame._append` with public `concat`;
   permit Pandas 3 as well as 2. This avoids forcing wheel-less Pandas 2 onto
   Python 3.15. The targeted manager/export/results suite passes on 2.3.3 and 3.1.1.

Regression coverage lives in `tests/test_conversion_regressions.py` and the cache
tests. The full slim distribution additionally exercises real HTTP contracts,
native PDF and routed PDF conversions in the container repository.

## Review checklist

- Recheck #272/#274/#4875/#715 before rebasing or publishing.
- Run upstream's standard/full-model CI as well as the slim distribution tests.
- Retain author attribution when incorporating the existing PRs: #272 is by
  `tim-roethig` (head `a082ec9d496e42b6094e0a4ca4f6660c5a37a676`), #274 by `ibariens`
  (head `6ebae42351fa2151797c01e27cd2b95067fcae8f`).
- Do not create remote branches or PRs until explicitly approved.
