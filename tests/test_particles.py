"""Tests for particles read into their typed document."""

import orjson
import pytest
from PIL import Image

from anvil.api.world.particles import Particle, _ParticleDocument
from anvil.lib import config
from anvil.lib.jsonmodel import JsonFile
from anvil.lib.lib import AnvilIO

_SMOKE = {
    "format_version": "1.10.0",
    "particle_effect": {
        "description": {
            "identifier": "smoke",
            "basic_render_parameters": {
                "material": "particles_alpha",
                "texture": "textures/particle/particles",
            },
        },
        "curves": {
            "variable.fade": {
                "type": "linear",
                "input": "v.particle_age",
                "horizontal_range": "v.particle_lifetime",
                "nodes": [1, 0],
            }
        },
        "events": {
            "puff": {"particle_effect": {"effect": "spark", "type": "particle"}},
            "boom": {"sound_effect": {"event_name": "random.explode"}},
        },
        "components": {
            "minecraft:emitter_rate_instant": {"num_particles": 8},
            "minecraft:emitter_lifetime_once": {"active_time": 1},
            "minecraft:emitter_shape_sphere": {"radius": 0.5, "direction": "outwards"},
            "minecraft:particle_initial_speed": "math.random(1, 2)",
            "minecraft:particle_lifetime_expression": {"max_lifetime": 2},
            "minecraft:particle_lifetime_events": {"expiration_event": "puff"},
            "minecraft:particle_appearance_billboard": {
                "size": [0.2, "v.fade * 0.2"],
                "facing_camera_mode": "lookat_xyz",
                "uv": {"texture_width": 128, "texture_height": 128, "uv": [0, 0]},
            },
            "minecraft:particle_appearance_tinting": {
                "color": {"gradient": {"0.0": "#ffffffff"}, "interpolant": "v.fade"}
            },
            "minecraft:particle_appearance_lighting": {},
        },
    },
}


def test_particle_document_round_trips():
    document = _ParticleDocument.__from_json__(_SMOKE)
    components = document.particle_effect.components
    assert components.emitter_rate_instant.num_particles == 8
    assert components.particle_appearance_billboard.size == (0.2, "v.fade * 0.2")
    assert AnvilIO._normalize_json_like(document) == _SMOKE


@pytest.fixture
def particles(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(Particle, "_queued_particles", set())
    monkeypatch.setattr(Particle, "_non_queued_particles", set())
    folder = tmp_path / "assets" / "particles"
    folder.mkdir(parents=True)
    Image.new("RGBA", (16, 16)).save(folder / "smoke.png")

    def write(name, content):
        (folder / f"{name}.particle.json").write_bytes(orjson.dumps(content))

    return write


def test_particle_reads_its_file_and_renames_references(particles):
    spark = orjson.loads(orjson.dumps(_SMOKE))
    spark["particle_effect"]["description"]["identifier"] = "spark"
    del spark["particle_effect"]["events"]
    particles("smoke", _SMOKE)
    particles("spark", spark)

    with config.override(NAMESPACE="testns"):
        smoke = Particle("smoke", color="smoke")
        exported = AnvilIO._normalize_json_like(smoke._document)
    effect = exported["particle_effect"]
    assert effect["description"]["identifier"] == "testns:smoke"
    assert effect["description"]["basic_render_parameters"]["texture"] == (
        "textures/testns/test/particle/smoke"
    )
    assert effect["events"]["puff"]["particle_effect"]["effect"] == "testns:spark"
    assert Particle._non_queued_particles == {"spark"}
    assert isinstance(smoke, JsonFile)


def test_particle_refuses_an_unknown_component(particles):
    broken = orjson.loads(orjson.dumps(_SMOKE))
    broken["particle_effect"]["components"]["minecraft:emitter_rate_magic"] = {}
    particles("smoke", broken)
    with pytest.raises(ValueError, match="minecraft:emitter_rate_magic"):
        Particle("smoke", color="smoke")


def test_particle_nested_events_namespaced_id_and_queue_lifecycle(
    particles, monkeypatch
):
    from anvil.api.core.core import ANVIL
    from anvil.api.pbr.texture_set import TextureSet

    monkeypatch.setattr(ANVIL, "_objects_list", [])
    spark = orjson.loads(orjson.dumps(_SMOKE))
    spark["particle_effect"]["description"]["identifier"] = "testns:spark"
    del spark["particle_effect"]["events"]
    ember = orjson.loads(orjson.dumps(_SMOKE))
    ember["particle_effect"]["description"]["identifier"] = "ember"
    del ember["particle_effect"]["events"]

    nested = orjson.loads(orjson.dumps(_SMOKE))
    nested["particle_effect"]["description"]["identifier"] = "testns:smoke"
    nested["particle_effect"]["events"] = {
        "chain": {
            "sequence": [
                {"particle_effect": {"effect": "spark", "type": "particle"}},
                {
                    "randomize": [
                        {
                            "weight": 1,
                            "particle_effect": {"effect": "ember", "type": "particle"},
                        }
                    ]
                },
            ]
        }
    }
    particles("smoke", nested)
    particles("spark", spark)
    particles("ember", ember)

    with config.override(NAMESPACE="testns"):
        smoke = Particle("smoke", color="smoke").queue()
        smoke.queue()  # idempotent
        exported = AnvilIO._normalize_json_like(smoke._document)

    seq = exported["particle_effect"]["events"]["chain"]["sequence"]
    assert seq[0]["particle_effect"]["effect"] == "testns:spark"
    assert seq[1]["randomize"][0]["particle_effect"]["effect"] == "testns:ember"
    assert Particle._non_queued_particles == {"spark", "ember"}
    # TextureSet is queued during Particle.queue(), not inside __export__()
    assert any(isinstance(o, TextureSet) for o in ANVIL._objects_list)
    assert ANVIL._objects_list.count(smoke) == 1

    with pytest.raises(ValueError, match="ember spark"):
        smoke.__check_errors__()


def test_particle_without_color_keeps_json_texture(particles, monkeypatch):
    from anvil.api.core.core import ANVIL
    from anvil.api.pbr.texture_set import TextureSet

    monkeypatch.setattr(ANVIL, "_objects_list", [])
    drop_sugar = orjson.loads(orjson.dumps(_SMOKE))
    drop_sugar["particle_effect"]["description"]["identifier"] = "drop_sugar"
    del drop_sugar["particle_effect"]["events"]
    particles("drop_sugar", drop_sugar)

    with config.override(NAMESPACE="testns"):
        particle = Particle("drop_sugar").queue()
        exported = AnvilIO._normalize_json_like(particle._document)

    description = exported["particle_effect"]["description"]
    assert description["identifier"] == "testns:drop_sugar"
    assert description["basic_render_parameters"]["texture"] == (
        "textures/particle/particles"
    )
    assert particle._texture_set is None
    assert not any(isinstance(o, TextureSet) for o in ANVIL._objects_list)
    assert ANVIL._objects_list.count(particle) == 1


@pytest.mark.parametrize(
    "kwargs",
    [{"normal": "n"}, {"height": "h"}, {"mer": "m"}, {"mers": "ms"}],
)
def test_particle_without_color_rejects_pbr_maps(kwargs):
    with pytest.raises(ValueError, match="Particle PBR maps require a custom"):
        Particle("drop_sugar", **kwargs)


@pytest.mark.parametrize("texture", ["", "   "])
def test_particle_without_color_rejects_blank_texture(particles, texture):
    blank = orjson.loads(orjson.dumps(_SMOKE))
    blank["particle_effect"]["description"]["basic_render_parameters"]["texture"] = (
        texture
    )
    del blank["particle_effect"]["events"]
    particles("smoke", blank)

    with config.override(NAMESPACE="testns"):
        with pytest.raises(ValueError, match="basic_render_parameters.texture"):
            Particle("smoke")

        smoke = Particle("smoke", color="smoke")
        exported = AnvilIO._normalize_json_like(smoke._document)

    assert (
        exported["particle_effect"]["description"]["basic_render_parameters"]["texture"]
        == "textures/testns/test/particle/smoke"
    )


@pytest.mark.parametrize("color", ["", "   "])
def test_particle_rejects_blank_color(color):
    with pytest.raises(ValueError, match="cannot be empty"):
        Particle("smoke", color=color)


def test_client_particle_effect_without_color(particles, monkeypatch):
    from anvil.api.actors.entity import Entity
    from anvil.api.core.core import ANVIL
    from anvil.api.pbr.texture_set import TextureSet
    from anvil.lib.translator import AnvilTranslator

    monkeypatch.setattr(ANVIL, "_objects_list", [])
    monkeypatch.setattr(AnvilTranslator, "add_localization_entry", lambda *a: None)
    drop_sugar = orjson.loads(orjson.dumps(_SMOKE))
    drop_sugar["particle_effect"]["description"]["identifier"] = "drop_sugar"
    del drop_sugar["particle_effect"]["events"]
    particles("drop_sugar", drop_sugar)

    with config.override(NAMESPACE="testns", PROJECT_NAME="proj"):
        description = Entity("testns:ghost").client.description
        description.particle_effect("drop_sugar")

    assert description.particle_effects["drop_sugar"] == "testns:drop_sugar"
    assert any(isinstance(o, Particle) for o in ANVIL._objects_list)
    assert not any(isinstance(o, TextureSet) for o in ANVIL._objects_list)
