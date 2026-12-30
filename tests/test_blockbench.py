import base64
import io
import tempfile
from pathlib import Path

from PIL import Image

from anvil.lib.blockbench import _TexturesManager


def test_texture_layer_blending():
    # Construct a bbmodel with texture having layers
    bbmodel = {
        "model_identifier": "test_model",
        "textures": [
            {
                "name": "grass_side.tga",
                "path": "",
                "folder": "",
                "namespace": "",
                "id": "151",
                "group": "",
                "scope": 0,
                "width": 8,
                "height": 8,
                "uv_width": 16,
                "uv_height": 16,
                "particle": False,
                "use_as_default": True,
                "layers_enabled": True,
                "sync_to_project": "",
                "file_format": "tga",
                "render_mode": "default",
                "render_sides": "auto",
                "wrap_mode": "limited",
                "pbr_channel": "color",
                "fps": 7,
                "frame_time": 1,
                "frame_order_type": "loop",
                "frame_order": "",
                "frame_interpolate": False,
                "visible": True,
                "internal": True,
                "saved": False,
                "uuid": "c3b51bd7-b150-9a50-2b50-03c000de3956",
                "layers": [
                    {
                        "name": "default",
                        "offset": [0, 0],
                        "scale": [1, 1],
                        "opacity": 100,
                        "visible": True,
                        "blend_mode": "default",
                        "width": 8,
                        "height": 8,
                        "data_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAYAAADED76LAAAASElEQVR4AbyOuw0AIQxDrSxyy5xuyugWSUUHFbBIiizArw6UWH6d9WQSkXaCMGJm8GBm0KsJT/H5VLEMQ7LtjcHPATVml3msAwAA//9SSo2eAAAABklEQVQDANgeS0FRbJOqAAAAAElFTkSuQmCC",
                    },
                    {
                        "name": "layer",
                        "offset": [0, 0],
                        "scale": [1, 1],
                        "opacity": 100,
                        "visible": True,
                        "blend_mode": "alpha_mask",
                        "width": 8,
                        "height": 8,
                        "data_url": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAYAAADED76LAAAAJElEQVR4AbyNsQ0AAAiDmob/X9YPZJOEFTpCIxTIpRfkkIfCAgAA//8PLzsWAAAABklEQVQDACFxIFFyN+SSAAAAAElFTkSuQmCC",
                    },
                ],
                "source": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAYAAADED76LAAAAQ0lEQVR4AbyNwQ0AIAgDCXE0N3A9BjBhBIYy4S+KvsGnTe/VpkURWS8QXKoKEUQEWMcos/eQZlbugo+k/lFg5vT/BBsAAP//4ct4wAAAAAZJREFUAwC25kDJMdXjKwAAAABJRU5ErkJggg==",
            }
        ],
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        # Instantiate _TexturesManager
        manager = _TexturesManager("test_model", "blocks", bbmodel)

        # Queue the texture
        manager.queue_texture("grass_side", dest_dir=tmpdir)

        # Export
        manager.__export__()

        # Verify that grass_side.tga was created in tmpdir
        tga_path = Path(tmpdir, "grass_side.tga")
        assert tga_path.exists()

        # Load the TGA and verify pixels match expected
        img = Image.open(tga_path).convert("RGBA")

        # Load the source image (precompiled/expected result)
        expected_bytes = base64.b64decode(
            bbmodel["textures"][0]["source"].split("base64,")[-1]
        )
        expected_img = Image.open(io.BytesIO(expected_bytes)).convert("RGBA")

        # Check size
        assert img.size == (8, 8)
        assert expected_img.size == (8, 8)

        # Check pixel values
        for y in range(8):
            for x in range(8):
                p_actual = img.getpixel((x, y))
                p_expected = expected_img.getpixel((x, y))

                # Check premultiplied match
                r_a, g_a, b_a, a_a = p_actual
                r_e, g_e, b_e, a_e = p_expected
                pm_a = (
                    round(r_a * a_a / 255.0),
                    round(g_a * a_a / 255.0),
                    round(b_a * a_a / 255.0),
                    a_a,
                )
                pm_e = (
                    round(r_e * a_e / 255.0),
                    round(g_e * a_e / 255.0),
                    round(b_e * a_e / 255.0),
                    a_e,
                )

                assert pm_a == pm_e, f"Mismatch at ({x}, {y}): {pm_a} != {pm_e}"


def _bbmodel(outliner: list, groups: list[dict], elements: list[dict], **extra) -> dict:
    return {
        "meta": {"format_version": "5.0", "model_format": "bedrock"},
        "model_identifier": "test_model",
        "resolution": {"width": 16, "height": 16},
        "visible_box": [1, 1, 0],
        "elements": elements,
        "groups": groups,
        "outliner": outliner,
        "textures": [],
        **extra,
    }


def _cube(uuid: str) -> dict:
    return {
        "uuid": uuid,
        "name": uuid,
        "type": "cube",
        "from": [0, 0, 0],
        "to": [1, 1, 1],
    }


def _group(uuid: str, name: str) -> dict:
    return {"uuid": uuid, "name": name, "origin": [0, 0, 0]}


def _bones(geometry) -> list[tuple[str, str | None, int]]:
    return [(bone.name, bone.parent, len(bone.cubes)) for bone in geometry.bones]


def test_geometry_starts_from_every_top_level_bone():
    from anvil.lib.blockbench import _ModelManager

    bbmodel = _bbmodel(
        outliner=[
            {
                "uuid": "g_body",
                "children": ["c1", {"uuid": "g_arm", "children": ["c2"]}],
            },
            {"uuid": "g_head", "children": ["c3"]},
        ],
        groups=[
            _group("g_body", "body"),
            _group("g_arm", "arm"),
            _group("g_head", "head"),
        ],
        elements=[_cube("c1"), _cube("c2"), _cube("c3")],
    )
    geometry = _ModelManager("test_model", "actors", bbmodel).geometry()
    assert _bones(geometry) == [
        ("body", None, 1),
        ("arm", "body", 1),
        ("head", None, 1),
    ]
    assert geometry.find("root") is None


def test_geometry_with_a_single_root_bone():
    from anvil.lib.blockbench import _ModelManager

    bbmodel = _bbmodel(
        outliner=[
            {
                "uuid": "g_root",
                "children": ["c1", {"uuid": "g_lid", "children": ["c2"]}],
            }
        ],
        groups=[_group("g_root", "root"), _group("g_lid", "lid")],
        elements=[_cube("c1"), _cube("c2")],
    )
    geometry = _ModelManager("test_model", "actors", bbmodel).geometry()
    assert _bones(geometry) == [("root", None, 1), ("lid", "root", 1)]


def test_geometry_accepts_null_collections():
    from anvil.lib.blockbench import _ModelManager

    bbmodel = _bbmodel(
        outliner=[{"uuid": "g_core", "children": ["c1"]}],
        groups=[_group("g_core", "core")],
        elements=[_cube("c1")],
        collections=None,
    )
    geometry = _ModelManager("test_model", "blocks", bbmodel).geometry()
    assert _bones(geometry) == [("core", None, 1)]


def test_model_manager_locator_rotation_export_flag_and_defensive_fields():
    from anvil.lib.blockbench import _ModelManager

    locator = {
        "uuid": "loc1",
        "name": "muzzle",
        "type": "locator",
        "position": [1, 2, 3],
        "rotation": [10, 20, 30],
    }
    hidden_cube = {**_cube("c_hidden"), "export": False}
    hidden_group = {**_group("g_hidden", "hidden"), "export": False}
    hidden_group_with_exported_child = {
        **_group("g_mixed", "mixed"),
        "export": False,
    }
    short_uv_cube = {
        **_cube("c_short_uv"),
        "faces": {"north": {"uv": []}},
    }
    bbox_visible = {
        "uuid": "bb_vis",
        "name": "bb_vis",
        "type": "bounding_box",
        "from": [0, 0, 0],
        "to": [4, 4, 4],
    }
    bbox_hidden = {
        "uuid": "bb_hid",
        "name": "bb_hid",
        "type": "bounding_box",
        "from": [0, 0, 0],
        "to": [4, 4, 4],
        "export": False,
    }

    bbmodel = _bbmodel(
        outliner=[
            {
                "uuid": "g_main",
                "children": ["c_short_uv", "c_hidden", "loc1", "bb_vis", "bb_hid"],
            },
            {"uuid": "g_hidden", "children": ["c_in_hidden"]},
            {"uuid": "g_mixed", "children": ["c_exported_in_hidden_group"]},
        ],
        groups=[
            _group("g_main", "main"),
            hidden_group,
            hidden_group_with_exported_child,
        ],
        elements=[
            short_uv_cube,
            hidden_cube,
            {**_cube("c_in_hidden"), "export": False},
            _cube("c_exported_in_hidden_group"),
            locator,
            bbox_visible,
            bbox_hidden,
        ],
    )
    bbmodel.pop("visible_box")

    manager = _ModelManager("test_model", "actors", bbmodel)
    geometry = manager.geometry()
    assert _bones(geometry) == [("main", None, 1), ("mixed", None, 1)]
    assert geometry.find("hidden") is None
    assert geometry.find("main").locators[0].rotation == (-10, -20, 30)

    voxel = manager.voxel_shape()
    assert len(voxel.find("main").boxes) == 1


def test_process_block_display_omits_defaults_and_keeps_gui_fit_to_frame():
    from anvil.lib.blockbench import _ModelManager

    bbmodel = _bbmodel(
        outliner=[{"uuid": "g_core", "children": ["c1"]}],
        groups=[_group("g_core", "core")],
        elements=[_cube("c1")],
        display={
            "thirdperson_righthand": {"rotation": [0, 0, 0]},
            "gui": {"fit_to_frame": True},
            "fixed": {"scale": [0.5, 0.5, 0.5]},
        },
    )
    geometry = _ModelManager("test_model", "blocks", bbmodel).geometry()
    transforms = geometry.item_display_transforms
    assert transforms is not None
    assert transforms.thirdperson_righthand is None
    assert transforms.gui is not None and transforms.gui.fit_to_frame is True
    assert transforms.fixed is not None and transforms.fixed.scale == (0.5, 0.5, 0.5)


def test_animations_manager_values_step_catmullrom_delays_and_multiline_timeline():
    from anvil.lib.blockbench.animations import _adjust_value, _AnimationsManager
    from anvil.lib.lib import AnvilIO

    assert _adjust_value(".5") == 0.5
    assert _adjust_value("-.5", negate=True) == 0.5
    assert _adjust_value("+1") == 1.0
    assert _adjust_value("1e-2") == 0.01
    assert _adjust_value(True) == "True"

    bbmodel = {
        "model_identifier": "test_model",
        "animations": [
            {
                "name": "swing",
                "loop": "once",
                "length": None,
                "anim_time_update": "   ",
                "start_delay": "0.2\n",
                "loop_delay": "1.0",
                "blend_weight": "0.75\n",
                "animators": {
                    "b1": {
                        "type": "bone",
                        "name": "arm",
                        "keyframes": [
                            {
                                "channel": "rotation",
                                "time": 0.0,
                                "interpolation": "step",
                                "data_points": [{"x": "0", "y": "0", "z": "0"}],
                            },
                            {
                                "channel": "rotation",
                                "time": 0.5,
                                "interpolation": "catmullrom",
                                "data_points": [{"x": ".5", "y": "1", "z": "2"}],
                            },
                        ],
                    },
                    "effects": {
                        "type": "effect",
                        "keyframes": [
                            {
                                "channel": "timeline",
                                "time": 0.25,
                                "data_points": [
                                    {"script": "v.a = 1;\nv.b = 2;"},
                                    {"script": "v.c = 3"},
                                ],
                            },
                            {
                                "channel": "sound",
                                "time": 0.5,
                                "data_points": [
                                    {"effect": "hit\n", "locator": "hand\n"}
                                ],
                            },
                        ],
                    },
                },
            },
            {
                "name": "idle_loop",
                "loop": "loop",
                "loop_delay": "1.5\n",
                "animators": {},
            },
        ],
    }

    mgr = _AnimationsManager("test_model", "actors", bbmodel)
    mgr.queue_animation("swing")
    mgr.queue_animation("idle_loop")
    all_exported = AnvilIO._normalize_json_like(mgr._file._document)["animations"]
    exported = all_exported["animation.test.test_model.swing"]
    assert "animation_length" not in exported
    assert "anim_time_update" not in exported
    assert exported["start_delay"] == "0.2"
    assert "loop_delay" not in exported
    assert exported["blend_weight"] == "0.75"
    assert exported["bones"]["arm"]["rotation"]["0.5"] == {
        "post": [-0.5, -1.0, 2.0],
        "lerp_mode": "catmullrom",
    }
    assert exported["timeline"] == {"0.25": ["v.a = 1;", "v.b = 2;", "v.c = 3;"]}
    assert exported["sound_effects"] == {"0.5": [{"effect": "hit", "locator": "hand"}]}
    assert all_exported["animation.test.test_model.idle_loop"]["loop_delay"] == "1.5"


def _png_data_url(
    color: tuple[int, int, int, int], size: tuple[int, int] = (4, 4)
) -> str:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def test_textures_manager_dotted_names_multi_dest_empty_source_and_blend():
    import pytest

    # Missing textures key is safe
    empty_mgr = _TexturesManager("empty", "blocks", {})
    assert empty_mgr._textures == {}

    # Dotted filename + multi-destination export
    bbmodel = {
        "textures": [
            {
                "name": "a.b.png",
                "width": 4,
                "height": 4,
                "source": _png_data_url((255, 0, 0, 255)),
            },
            {
                "name": "unembedded.png",
                "width": 4,
                "height": 4,
                "source": "",
            },
            {
                "name": "blended.png",
                "width": 4,
                "height": 4,
                "layers_enabled": True,
                "layers": [
                    {
                        "name": "base",
                        "offset": [0, 0],
                        "scale": [1, 1],
                        "opacity": 100,
                        "visible": True,
                        "blend_mode": "default",
                        "data_url": _png_data_url((0, 0, 0, 0)),
                    },
                    {
                        "name": "top",
                        "offset": [0, 0],
                        "scale": [1, 1],
                        "opacity": 100,
                        "visible": True,
                        "blend_mode": "multiply",
                        "data_url": _png_data_url((200, 100, 50, 255)),
                    },
                    {
                        "name": "zero_scale",
                        "offset": [0, 0],
                        "scale": [0, 0],
                        "opacity": 100,
                        "visible": True,
                        "blend_mode": "default",
                        "data_url": _png_data_url((0, 255, 0, 255)),
                    },
                ],
                "source": "",
            },
        ]
    }

    with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
        mgr = _TexturesManager("test_model", "blocks", bbmodel)
        assert "a.b" in mgr._textures
        mgr.queue_texture("a.b", dest_dir=tmp1)
        mgr.queue_texture("a.b", dest_dir=tmp2)
        mgr.queue_texture("blended", dest_dir=tmp1)
        mgr.__export__()

        assert (Path(tmp1) / "a.b.png").exists()
        assert (Path(tmp2) / "a.b.png").exists()

        # Multiply over transparent base should preserve top layer RGB, not darken to black
        with Image.open(Path(tmp1) / "blended.png") as blended_img:
            assert blended_img.convert("RGBA").getpixel((0, 0)) == (200, 100, 50, 255)

        bad_mgr = _TexturesManager("test_model", "blocks", bbmodel)
        bad_mgr.queue_texture("unembedded", dest_dir=tmp1)
        with pytest.raises(ValueError, match="no embedded image data"):
            bad_mgr.__export__()


def test_mesh_process_cubes_handles_empty_vertices_and_uv():
    from anvil.lib.blockbench.mesh import _Mesh

    empty_mesh = _Mesh(name="m", vertices={}, faces={})
    assert empty_mesh.process_cubes() == []

    mesh_with_empty_uv = _Mesh(
        name="m",
        vertices={
            "v0": [0, 0, 0],
            "v1": [1, 0, 0],
            "v2": [1, 1, 0],
            "v3": [0, 1, 0],
            "v4": [0, 0, 1],
            "v5": [1, 0, 1],
            "v6": [1, 1, 1],
            "v7": [0, 1, 1],
        },
        faces={
            "f0": {"vertices": ["v0", "v1", "v2", "v3"], "uv": {}},
        },
    )
    cubes = mesh_with_empty_uv.process_cubes()
    assert len(cubes) == 1
