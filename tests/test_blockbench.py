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
