import pytest

from smart_spatial_system.adaptive.context import DataContextService

FC = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [51, 35]},
            "properties": {"name": "x"},
        }
    ],
    "metadata": {"crs": "EPSG:4326", "password": "hidden"},
}


def test_resolves_named_reference_and_profiles_existing_helpers():
    seen = []
    service = DataContextService(lambda name, ref: seen.append((name, ref)) or FC)
    layers = service.resolve({"places": {"upload_ref": "upl-1"}})
    assert seen == [("places", {"upload_ref": "upl-1"})]
    assert "password" not in layers["places"]["metadata"]
    profile = service.profile(layers)
    assert profile["layers"][0]["feature_count"] == 1
    assert profile["extent"]["bbox"] == [51.0, 35.0, 51.0, 35.0]
    layers["places"]["features"].clear()
    assert len(FC["features"]) == 1


def test_reference_without_trusted_resolver_is_rejected():
    with pytest.raises(ValueError, match="resolver"):
        DataContextService().resolve({"places": {"source_ref": "https://example.test"}})


def test_named_inputs_only_and_no_arbitrary_fetch():
    for value in ("https://example.test/data", {"url": "https://example.test/data"}):
        with pytest.raises(ValueError):
            DataContextService().resolve({"places": value})


def test_source_and_upload_share_profile_and_no_reference_secrets_leak():
    service = DataContextService(lambda name, ref: FC)
    upload = service.resolve({"places": {"upload_ref": "secret-upload"}})
    source = service.resolve({"places": {"source_ref": "secret-source"}})
    assert service.profile(upload) == service.profile(source)
    assert "secret" not in str(service.profile(source))


def test_raster_or_ambiguous_reference_is_out_of_domain():
    service = DataContextService(lambda name, ref: FC)
    with pytest.raises(ValueError):
        service.resolve({"image": {"data": [[1]], "metadata": {"crs": "EPSG:4326"}}})
    with pytest.raises(ValueError):
        service.resolve({"sites": {"upload_ref": "one", "source_ref": "two"}})
