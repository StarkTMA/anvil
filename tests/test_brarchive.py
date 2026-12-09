import io
import os
import struct
from pathlib import Path

import pytest
from click.testing import CliRunner

import anvil.lib.brarchive as brarchive_mod
from anvil.cli import cli
from anvil.lib.brarchive import (
    MAGIC,
    BadArchiveError,
    BrArchive,
    BrArchivePacker,
    InvalidEntryError,
    SecurityError,
    UnsupportedVersionError,
    sanitize_path,
)


def test_empty_archive():
    buf = io.BytesIO()
    with BrArchive(buf, mode="w") as arc:
        pass

    raw = buf.getvalue()
    assert len(raw) == 16  # Only the 16-byte header
    reader = BrArchive.from_bytes(raw)
    assert len(reader) == 0
    assert reader.namelist() == []


def test_writestr_and_read_roundtrip():
    buf = io.BytesIO()
    with BrArchive(buf, mode="w") as arc:
        arc.writestr("entities/zombie.json", b'{"id":"zombie"}')
        arc.writestr("entities/skeleton.json", '{"id":"skeleton"}')

    raw = buf.getvalue()
    reader = BrArchive.from_bytes(raw)

    assert len(reader) == 2
    assert "entities/zombie.json" in reader
    assert "entities/creeper.json" not in reader
    assert reader["entities/zombie.json"] == b'{"id":"zombie"}'
    assert reader["entities/skeleton.json"] == b'{"id":"skeleton"}'
    assert set(reader.namelist()) == {"entities/zombie.json", "entities/skeleton.json"}
    assert set(iter(reader)) == {"entities/zombie.json", "entities/skeleton.json"}

    with pytest.raises(KeyError):
        _ = reader["non_existent.json"]


def test_binary_asset_preservation():
    mcb_bytes = b"\x7fMCB\x01\x00\xd2\x20\xde\x77\x00\xff" * 50
    buf = io.BytesIO()
    with BrArchive(buf, mode="w") as arc:
        arc.writestr("particles/spark.mcb", mcb_bytes)

    reader = BrArchive.from_bytes(buf.getvalue())
    assert reader.read("particles/spark.mcb") == mcb_bytes


def test_stream_slice_reading():
    payload = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    buf = io.BytesIO()
    with BrArchive(buf, mode="w") as arc:
        arc.writestr("sample.txt", payload)

    reader = BrArchive.from_bytes(buf.getvalue())
    with reader.open("sample.txt") as stream:
        assert stream.read(10) == b"0123456789"
        assert stream.tell() == 10
        assert stream.read(10) == b"ABCDEFGHIJ"
        stream.seek(0)
        assert stream.read() == payload


def test_deduplication_effectiveness():
    shared_data = b"TEXTURE_PIXEL_DATA" * 500  # 9000 bytes
    buf_dedup = io.BytesIO()
    with BrArchive(buf_dedup, mode="w", deduplicate=True) as arc:
        arc.writestr("tex/block1.png", shared_data)
        arc.writestr("tex/block2.png", shared_data)
        arc.writestr("tex/block3.png", shared_data)

    raw_dedup = buf_dedup.getvalue()
    expected_content_size = len(shared_data)  # stored once
    expected_archive_size = 16 + (3 * 256) + expected_content_size
    assert len(raw_dedup) == expected_archive_size

    # Without deduplication
    buf_no_dedup = io.BytesIO()
    with BrArchive(buf_no_dedup, mode="w", deduplicate=False) as arc:
        arc.writestr("tex/block1.png", shared_data)
        arc.writestr("tex/block2.png", shared_data)
        arc.writestr("tex/block3.png", shared_data)

    raw_no_dedup = buf_no_dedup.getvalue()
    assert len(raw_no_dedup) == 16 + (3 * 256) + (len(shared_data) * 3)

    # Both read back identical entries
    reader = BrArchive.from_bytes(raw_dedup)
    assert reader["tex/block1.png"] == shared_data
    assert reader["tex/block2.png"] == shared_data
    assert reader["tex/block3.png"] == shared_data


def test_pack_and_unpack_nested_directory(tmp_path):
    src_dir = tmp_path / "resource_pack"
    src_dir.mkdir()
    (src_dir / "manifest.json").write_bytes(b'{"format_version": 2}')

    textures = src_dir / "textures" / "items"
    textures.mkdir(parents=True)
    (textures / "diamond_sword.png").write_bytes(b"SWORD_PNG")
    (textures / "iron_axe.png").write_bytes(b"AXE_PNG")

    archive_file = tmp_path / "rp.brarchive"
    result = BrArchive.pack(src_dir, archive_file)
    assert result == archive_file
    assert archive_file.exists()

    # Unpack to destination
    dest_dir = tmp_path / "unpacked_rp"
    BrArchive.unpack(archive_file, dest_dir)

    assert (dest_dir / "manifest.json").read_bytes() == b'{"format_version": 2}'
    assert (
        dest_dir / "textures" / "items" / "diamond_sword.png"
    ).read_bytes() == b"SWORD_PNG"
    assert (dest_dir / "textures" / "items" / "iron_axe.png").read_bytes() == b"AXE_PNG"


def test_extract_single_entry(tmp_path):
    src_dir = tmp_path / "pack"
    src_dir.mkdir()
    (src_dir / "file1.txt").write_bytes(b"file 1")
    (src_dir / "file2.txt").write_bytes(b"file 2")

    archive_path = BrArchive.pack(src_dir, tmp_path / "test.brarchive")

    extract_dest = tmp_path / "extracted_single"
    with BrArchive(archive_path, mode="r") as arc:
        out_file = arc.extract("file2.txt", extract_dest)
        assert out_file.exists()
        assert out_file.read_bytes() == b"file 2"
        assert not (extract_dest / "file1.txt").exists()


def test_path_sanitization_and_security():
    assert (
        sanitize_path(r"models\entity\zombie.geo.json")
        == "models/entity/zombie.geo.json"
    )
    assert sanitize_path("/textures/blocks/stone.png/") == "textures/blocks/stone.png"

    with pytest.raises(InvalidEntryError):
        sanitize_path("")

    with pytest.raises(InvalidEntryError):
        sanitize_path("   ///   ")

    with pytest.raises(InvalidEntryError):
        sanitize_path("null\0byte.png")

    with pytest.raises(InvalidEntryError):
        sanitize_path("a" * 248)

    with pytest.raises(SecurityError):
        sanitize_path("../secret.txt")

    with pytest.raises(SecurityError):
        sanitize_path("sub/../../traversal.txt")

    with pytest.raises(SecurityError):
        sanitize_path("C:/System32/cmd.exe")


def test_security_traversal_on_extraction(tmp_path):
    buf = bytearray()
    buf.extend(struct.pack("<QII", MAGIC, 1, 1))

    desc = bytearray(256)
    evil_name = b"../../malicious.txt"
    desc[0] = len(evil_name)
    desc[1 : 1 + len(evil_name)] = evil_name
    struct.pack_into("<II", desc, 248, 0, 4)
    buf.extend(desc)
    buf.extend(b"DATA")

    with pytest.raises(SecurityError):
        BrArchive.from_bytes(bytes(buf))


def test_corrupt_archive_detection():
    # Bad magic
    with pytest.raises(BadArchiveError):
        BrArchive.from_bytes(struct.pack("<QII", 0x11223344, 0, 1))

    # Unsupported version
    with pytest.raises(UnsupportedVersionError):
        BrArchive.from_bytes(struct.pack("<QII", MAGIC, 0, 99))

    # Truncated descriptor table
    with pytest.raises(BadArchiveError):
        BrArchive.from_bytes(struct.pack("<QII", MAGIC, 5, 1) + b"\x00" * 20)

    # Content offset exceeds total archive size
    bad_offset_archive = bytearray()
    bad_offset_archive.extend(struct.pack("<QII", MAGIC, 1, 1))
    desc = bytearray(256)
    name = b"test.txt"
    desc[0] = len(name)
    desc[1 : 1 + len(name)] = name
    struct.pack_into("<II", desc, 248, 9999, 100)  # offset 9999 out of bounds
    bad_offset_archive.extend(desc)
    bad_offset_archive.extend(b"SHORT")
    with pytest.raises(BadArchiveError):
        BrArchive.from_bytes(bytes(bad_offset_archive))


def test_exclude_patterns_on_pack(tmp_path):
    src_dir = tmp_path / "dirty_folder"
    src_dir.mkdir()
    (src_dir / "valid.json").write_bytes(b"{}")
    (src_dir / "Thumbs.db").write_bytes(b"thumbs")
    (src_dir / "temp.tmp").write_bytes(b"temp")
    git_dir = src_dir / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_bytes(b"gitconfig")

    arc_path = BrArchive.pack(src_dir, tmp_path / "cleaned.brarchive")
    with BrArchive(arc_path, mode="r") as arc:
        assert arc.namelist() == ["valid.json"]


def test_cli_integration(tmp_path):
    runner = CliRunner()

    src_dir = tmp_path / "cli_test_pack"
    src_dir.mkdir()
    (src_dir / "data1.json").write_bytes(b'{"val": 1}')
    (src_dir / "data2.json").write_bytes(b'{"val": 1}')

    archive_file = tmp_path / "cli_pack.brarchive"

    # 1. pack
    res_pack = runner.invoke(
        cli, ["brarchive", "pack", str(src_dir), "-o", str(archive_file)]
    )
    assert res_pack.exit_code == 0, res_pack.output
    assert archive_file.exists()

    # 2. list
    res_list = runner.invoke(cli, ["archive", "list", str(archive_file)])
    assert res_list.exit_code == 0, res_list.output
    assert "data1.json" in res_list.output
    assert "data2.json" in res_list.output
    assert "Deduplication save:" in res_list.output

    # 3. extract single
    extract_target = tmp_path / "cli_single"
    res_extract = runner.invoke(
        cli,
        [
            "bra",
            "extract",
            str(archive_file),
            "-e",
            "data1.json",
            "-o",
            str(extract_target),
        ],
    )
    assert res_extract.exit_code == 0, res_extract.output
    assert (extract_target / "data1.json").read_bytes() == b'{"val": 1}'

    # 4. unpack
    unpack_target = tmp_path / "cli_unpacked"
    res_unpack = runner.invoke(
        cli, ["brarch", "u", str(archive_file), "-o", str(unpack_target)]
    )
    assert res_unpack.exit_code == 0, res_unpack.output
    assert (unpack_target / "data1.json").read_bytes() == b'{"val": 1}'
    assert (unpack_target / "data2.json").read_bytes() == b'{"val": 1}'


# ---------------------------------------------------------------------------
# Baking packs into the __brarchive layout
# ---------------------------------------------------------------------------


def _descriptors(path: Path) -> list[tuple[str, int, int]]:
    raw = path.read_bytes()
    _, count, _ = struct.unpack_from("<QII", raw, 0)
    out = []
    for i in range(count):
        d = 16 + i * 256
        name = raw[d + 1 : d + 1 + raw[d]].decode()
        offset, size = struct.unpack_from("<II", raw, d + 248)
        out.append((name, offset, size))
    return out


def test_empty_entries_point_at_offset_zero(tmp_path):
    arc = BrArchive(deduplicate=False)
    arc.writestr("a.json", b"{}")
    arc.writestr("b.ogg", b"")
    arc.writestr("c.json", b"[]")
    path = arc.save(tmp_path / "x.brarchive")
    assert _descriptors(path) == [("a.json", 0, 2), ("b.ogg", 0, 0), ("c.json", 2, 2)]


def _make_pack(root: Path) -> Path:
    files = {
        "manifest.json": b"{}",
        "pack_icon.png": b"png",
        "textures/terrain_texture.json": b'{"t":1}',
        "textures/item_texture.json": b'{"i":1}',
        "textures/starktma/blocks/ruby_ore.png": b"ruby",
        "sounds/mob/hit.ogg": b"ogg",
        "materials/entity.material": b"mat",
        "structures/house.mcstructure": b"nbt",
        "texts/en_US.lang": b"lang",
        "entity/thing.entity.json": b'{"e":1}',
        "scripts/main.js": b"js",
    }
    for rel, data in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return root


def test_bake_pack_layout(tmp_path):
    pack = _make_pack(tmp_path / "RP")
    BrArchivePacker.bake(pack)
    arc = pack / "__brarchive"

    archives = sorted(p.relative_to(arc).as_posix() for p in arc.rglob("*.brarchive"))
    assert archives == [
        "entity.brarchive",
        "materials.brarchive",
        "sounds.brarchive",
        "sounds/mob.brarchive",
        "structures.brarchive",
        "texts.brarchive",
        "textures.brarchive",
        "textures/starktma.brarchive",
        "textures/starktma/blocks.brarchive",
    ]
    # One archive per folder, bare names, sorted; folders with only subfolders are empty
    assert _descriptors(arc / "textures.brarchive") == [
        ("item_texture.json", 0, 7),
        ("terrain_texture.json", 7, 7),
    ]
    assert _descriptors(arc / "textures/starktma.brarchive") == []
    assert _descriptors(arc / "textures/starktma/blocks.brarchive") == [
        ("ruby_ore.png", 0, 4)
    ]
    # Files that stay loose are listed as empty entries
    assert _descriptors(arc / "texts.brarchive") == [("en_US.lang", 0, 0)]
    # Sounds, materials and structures are stored with their data
    assert _descriptors(arc / "structures.brarchive") == [("house.mcstructure", 0, 3)]
    assert _descriptors(arc / "sounds/mob.brarchive") == [("hit.ogg", 0, 3)]
    assert _descriptors(arc / "materials.brarchive") == [("entity.material", 0, 3)]

    # Stored files are removed, except the ones the game also reads loose
    assert not (pack / "textures/item_texture.json").exists()
    assert (pack / "textures/terrain_texture.json").exists()
    assert not (pack / "textures/starktma").exists()
    assert not (pack / "entity").exists()
    assert not (pack / "sounds").exists()
    assert not (pack / "materials").exists()
    assert not (pack / "structures").exists()
    assert (pack / "texts/en_US.lang").exists()
    # The pack root and scripts are left alone
    assert (pack / "manifest.json").exists() and (pack / "pack_icon.png").exists()
    assert (pack / "scripts/main.js").exists()
    assert not (arc / "scripts.brarchive").exists()


def test_bake_packs_loot_tables(tmp_path):
    pack = tmp_path / "BP"
    (pack / "loot_tables/entities").mkdir(parents=True)
    (pack / "loot_tables/entities/ruby_golem.json").write_bytes(b'{"pools":[]}')
    BrArchivePacker.bake(pack)
    assert not (pack / "loot_tables").exists()
    arc = BrArchive(pack / "__brarchive/loot_tables/entities.brarchive")
    assert arc.read("ruby_golem.json") == b'{"pools":[]}'


def test_brarchive_build_archives_from_memory(tmp_path, monkeypatch):
    from anvil.lib import config
    from anvil.lib.lib import AnvilIO, Directory

    monkeypatch.chdir(tmp_path)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/hit.ogg").write_bytes(b"ogg")
    with config.override(
        NAMESPACE="testns",
        PROJECT_NAME="proj",
        _EXPORT_TARGET="local",
        _BRARCHIVE=True,
        _MINIFY=True,
        _ADD_STAMP=False,
    ) as cfg:
        rp = cfg.RP_PATH
        AnvilIO.file("thing.entity.json", {"e": 1}, rp / "entity", "w")
        AnvilIO.file("terrain_texture.json", {"t": 1}, rp / "textures", "w")
        AnvilIO.file("en_US.lang", "a=b", rp / "texts", "w")
        AnvilIO.file("manifest.json", {"m": 1}, rp, "w")
        Directory.copy_files(tmp_path / "assets", rp / "sounds/mob", "hit.ogg")

        # Stored files never reach the disk; loose ones do
        assert not (rp / "entity").exists()
        assert not (rp / "sounds").exists()
        assert (rp / "textures/terrain_texture.json").exists()
        assert (rp / "texts/en_US.lang").exists()
        assert (rp / "manifest.json").exists()

        BrArchivePacker.bake(rp)

    arc = rp / "__brarchive"
    assert BrArchive(arc / "entity.brarchive").read("thing.entity.json") == b'{"e":1}'
    assert _descriptors(arc / "sounds.brarchive") == []
    assert BrArchive(arc / "sounds/mob.brarchive").read("hit.ogg") == b"ogg"
    assert _descriptors(arc / "texts.brarchive") == [("en_US.lang", 0, 0)]
    assert (
        BrArchive(arc / "textures.brarchive").read("terrain_texture.json") == b'{"t":1}'
    )


def test_read_infolist_reads_metadata_without_loading_payloads(tmp_path, monkeypatch):
    src_dir = tmp_path / "pack"
    src_dir.mkdir()
    (src_dir / "a.txt").write_bytes(b"hello")
    (src_dir / "b.txt").write_bytes(b"hello")

    archive_path = BrArchive.pack(src_dir, tmp_path / "meta.brarchive")

    # Ensure BrArchive.load (full payload load) is not invoked by read_infolist or CLI list
    monkeypatch.setattr(
        BrArchive,
        "load",
        lambda *a, **k: (_ for _ in ()).throw(
            AssertionError("Should not load full payloads")
        ),
    )

    infos = BrArchive.read_infolist(archive_path)
    assert [i.name for i in infos] == ["a.txt", "b.txt"]
    assert [i.size for i in infos] == [5, 5]

    res = CliRunner().invoke(cli, ["brarchive", "list", str(archive_path)])
    assert res.exit_code == 0, res.output
    assert "a.txt" in res.output and "b.txt" in res.output
    assert "Deduplication save:" in res.output

    # Rejects truncated/corrupt files
    bad_file = tmp_path / "bad.brarchive"
    bad_file.write_bytes(struct.pack("<QII", MAGIC, 3, 1) + b"\x00" * 10)
    with pytest.raises(BadArchiveError):
        BrArchive.read_infolist(bad_file)


def _raw_archive_from_descriptors(
    entries: list[tuple[bytes, int, int]], payload: bytes = b""
) -> bytes:
    buf = bytearray(struct.pack("<QII", MAGIC, len(entries), 1))
    for name_bytes, offset, size in entries:
        desc = bytearray(256)
        desc[0] = len(name_bytes)
        desc[1 : 1 + len(name_bytes)] = name_bytes
        struct.pack_into("<II", desc, 248, offset, size)
        buf.extend(desc)
    buf.extend(payload)
    return bytes(buf)


def test_to_bytes_uint32_overflow_raises_bad_archive_error(monkeypatch):
    monkeypatch.setattr(brarchive_mod, "MAX_UINT32", 16)

    # Single entry exceeding limit
    arc_single = BrArchive()
    arc_single.writestr("big.bin", b"x" * 17)
    with pytest.raises(BadArchiveError, match="size"):
        arc_single.to_bytes()

    # Cumulative size exceeding limit with deduplicate=False
    arc_no_dedup = BrArchive(deduplicate=False)
    arc_no_dedup.writestr("a.bin", b"A" * 10)
    arc_no_dedup.writestr("b.bin", b"B" * 10)
    with pytest.raises(BadArchiveError, match="content size"):
        arc_no_dedup.to_bytes()

    # Cumulative unique size exceeding limit with deduplicate=True
    arc_dedup_overflow = BrArchive(deduplicate=True)
    arc_dedup_overflow.writestr("a.bin", b"A" * 10)
    arc_dedup_overflow.writestr("b.bin", b"B" * 10)
    with pytest.raises(BadArchiveError, match="content size"):
        arc_dedup_overflow.to_bytes()

    # Deduplicated identical entries whose unique payload fits within limit succeed
    arc_dedup_ok = BrArchive(deduplicate=True)
    arc_dedup_ok.writestr("a.bin", b"A" * 10)
    arc_dedup_ok.writestr("b.bin", b"A" * 10)
    assert len(BrArchive.from_bytes(arc_dedup_ok.to_bytes())) == 2


def test_write_mode_context_manager_close_and_atomic_save(tmp_path, monkeypatch):
    # Invalid modes raise ValueError instead of silently falling back to read mode
    for bad_mode in ("a", "z", "rbb", ""):
        with pytest.raises(ValueError, match="Invalid mode"):
            BrArchive(tmp_path / "ignored.brarchive", mode=bad_mode)

    # mode="x" refuses existing files and creates new ones exclusively
    existing = tmp_path / "existing.brarchive"
    existing.write_bytes(b"KEEP_ME")
    with pytest.raises(FileExistsError):
        BrArchive(existing, mode="x")
    assert existing.read_bytes() == b"KEEP_ME"

    race_target = tmp_path / "race.brarchive"
    with pytest.raises(FileExistsError):
        with BrArchive(race_target, mode="x") as arc:
            arc.writestr("a.txt", b"hello")
            race_target.write_bytes(b"CREATED_DURING_CONTEXT")
    assert race_target.read_bytes() == b"CREATED_DURING_CONTEXT"

    created = tmp_path / "fresh.brarchive"
    with BrArchive(created, mode="xb") as arc:
        arc.writestr("ok.txt", b"123")
    assert BrArchive(created).read("ok.txt") == b"123"

    # Exception inside with-block skips writing partial/corrupt data (file & stream)
    preexisting = tmp_path / "preserve.brarchive"
    preexisting.write_bytes(b"ORIGINAL")
    with pytest.raises(RuntimeError, match="boom"):
        with BrArchive(preexisting, mode="w") as arc:
            arc.writestr("partial.txt", b"bad")
            raise RuntimeError("boom")
    assert preexisting.read_bytes() == b"ORIGINAL"
    arc.close()
    assert preexisting.read_bytes() == b"ORIGINAL"

    buf = io.BytesIO()
    with pytest.raises(RuntimeError, match="boom"):
        with BrArchive(buf, mode="w") as stream_arc:
            stream_arc.writestr("partial.txt", b"bad")
            raise RuntimeError("boom")
    assert buf.getvalue() == b""
    stream_arc.close()
    assert buf.getvalue() == b""

    # Calling close() multiple times only writes once
    stream = io.BytesIO()
    multi = BrArchive(stream, mode="w")
    multi.writestr("one.txt", b"payload")
    single_size = len(multi.to_bytes())
    multi.close()
    multi.close()
    assert len(stream.getvalue()) == single_size

    # Atomic save preserves pre-existing archive and leaves no .part temp files on error
    target = tmp_path / "atomic.brarchive"
    seed = BrArchive()
    seed.writestr("v1.txt", b"v1")
    seed.save(target)
    original_bytes = target.read_bytes()

    failing = BrArchive()
    failing.writestr("v2.txt", b"v2")

    def _fail_replace(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", _fail_replace)
    with pytest.raises(OSError, match="disk full"):
        failing.save(target)

    assert target.read_bytes() == original_bytes
    assert list(tmp_path.glob("*.part")) == []


def test_duplicate_descriptor_names_rejected_and_writestr_stays_synced(tmp_path):
    dup_exact = _raw_archive_from_descriptors(
        [(b"dup.txt", 0, 1), (b"dup.txt", 1, 1)], payload=b"ab"
    )
    dup_canonical = _raw_archive_from_descriptors(
        [(b"a/b.txt", 0, 1), (rb"a\b.txt", 1, 1)], payload=b"ab"
    )

    for label, raw in [("exact", dup_exact), ("canonical", dup_canonical)]:
        with pytest.raises(BadArchiveError, match="Duplicate entry name"):
            BrArchive.from_bytes(raw)
        path = tmp_path / f"{label}.brarchive"
        path.write_bytes(raw)
        with pytest.raises(BadArchiveError, match="Duplicate entry name"):
            BrArchive.read_infolist(path)

    # Overwriting via writestr keeps infolist(), namelist(), and getinfo() synchronized
    arc = BrArchive()
    arc.writestr("a.txt", b"123")
    arc.writestr("a.txt", b"123456")
    assert arc.namelist() == ["a.txt"]
    assert len(arc.infolist()) == len(arc.namelist()) == 1
    assert arc.getinfo("a.txt").size == 6


def test_ntfs_alternate_data_streams_rejected():
    for bad in ("foo.txt:stream", "dir/file.txt:Zone.Identifier", ":hidden"):
        with pytest.raises(SecurityError):
            sanitize_path(bad)

    raw_ads = _raw_archive_from_descriptors(
        [(b"file.txt:hidden", 0, 4)], payload=b"DATA"
    )
    with pytest.raises(SecurityError):
        BrArchive.from_bytes(raw_ads)


def test_pack_preserves_dotted_filenames(tmp_path):
    src_dir = tmp_path / "pack.1.0"
    src_dir.mkdir()
    (src_dir / "a.json").write_bytes(b"{}")

    # Default output from dotted directory
    out_dir_default = BrArchive.pack(src_dir)
    assert out_dir_default == tmp_path / "pack.1.0.brarchive"
    assert out_dir_default.exists()

    # Explicit output with dotted version name
    out_explicit = BrArchive.pack(src_dir, tmp_path / "release.1.2.3")
    assert out_explicit == tmp_path / "release.1.2.3.brarchive"
    assert out_explicit.exists()

    # Explicit output already ending with .brarchive is not doubled
    out_suffixed = BrArchive.pack(src_dir, tmp_path / "release.1.2.3.brarchive")
    assert out_suffixed == tmp_path / "release.1.2.3.brarchive"

    # Single dotted file with default output
    src_file = tmp_path / "asset.v2.png"
    src_file.write_bytes(b"PNG")
    out_file_default = BrArchive.pack(src_file)
    assert out_file_default == tmp_path / "asset.v2.png.brarchive"
    assert BrArchive(out_file_default).read("asset.v2.png") == b"PNG"


def test_brarchive_packer_clear_symlinks_and_atomic_bake(tmp_path, monkeypatch):
    from anvil.lib import config

    monkeypatch.chdir(tmp_path)

    with config.override(
        NAMESPACE="testns",
        PROJECT_NAME="proj",
        _EXPORT_TARGET="local",
        _BRARCHIVE=True,
    ) as cfg:
        rp = cfg.RP_PATH
        bp = cfg.BP_PATH
        assert BrArchivePacker.capture(rp / "entity/a.entity.json", b"{}")
        assert BrArchivePacker.capture(bp / "entities/b.json", b"{}")

        # Scoped clear removes only entries for the specified pack
        BrArchivePacker.clear(rp)
        remaining = list(BrArchivePacker._memory.keys())
        assert len(remaining) == 1
        assert remaining[0].is_relative_to(bp.resolve())

        BrArchivePacker.clear()
        assert BrArchivePacker._memory == {}

    # Seed valid baked archive first, then simulate failure mid-bake on update
    pack = tmp_path / "pack_atomic"
    (pack / "entity").mkdir(parents=True)
    (pack / "entity/a.entity.json").write_bytes(b"OLD")
    assert BrArchivePacker.bake(pack) == 1
    assert (
        BrArchive(pack / "__brarchive/entity.brarchive").read("a.entity.json") == b"OLD"
    )

    with config.override(
        NAMESPACE="testns",
        PROJECT_NAME="proj",
        _EXPORT_TARGET="local",
        _BRARCHIVE=True,
    ) as cfg:
        real_rp = cfg.RP_PATH
        (real_rp / "entity").mkdir(parents=True)
        (real_rp / "entity/a.entity.json").write_bytes(b"OLD")
        assert BrArchivePacker.bake(real_rp) == 1

        loose_sound = real_rp / "sounds/mob/hit.ogg"
        loose_sound.parent.mkdir(parents=True)
        loose_sound.write_bytes(b"OGG")
        assert BrArchivePacker.capture(
            real_rp / "entity/new.entity.json", b'{"new":true}'
        )
        captured_snapshot = dict(BrArchivePacker._memory)

        original_save = BrArchive.save
        save_calls = 0

        def _fail_on_second(self, path, *, exclusive=False):
            nonlocal save_calls
            save_calls += 1
            if save_calls == 2:
                raise OSError("simulated bake failure")
            return original_save(self, path, exclusive=exclusive)

        monkeypatch.setattr(BrArchive, "save", _fail_on_second)
        with pytest.raises(OSError, match="simulated bake failure"):
            BrArchivePacker.bake(real_rp)

        # Previous __brarchive, _memory, and loose files remain intact; no staging dir leaks
        assert (
            BrArchive(real_rp / "__brarchive/entity.brarchive").read("a.entity.json")
            == b"OLD"
        )
        assert BrArchivePacker._memory == captured_snapshot
        assert loose_sound.exists()
        assert not any(p.name.startswith(".__brarchive") for p in real_rp.iterdir())


def test_brarchive_packer_symlinked_pack_path(tmp_path, monkeypatch):
    from anvil.lib import config

    monkeypatch.chdir(tmp_path)

    real_root = tmp_path / "real_root"
    real_root.mkdir()
    link_root = tmp_path / "link_root"
    try:
        link_root.symlink_to(real_root, target_is_directory=True)
    except OSError:
        pytest.skip("Directory symlinks are not permitted in this environment.")

    with config.override(
        NAMESPACE="testns",
        PROJECT_NAME="proj",
        _EXPORT_TARGET="local",
        _BRARCHIVE=True,
    ) as cfg:
        # Point both resolved RP and symlink path at the same underlying directory
        real_rp = cfg.RP_PATH.resolve()
        real_rp.mkdir(parents=True, exist_ok=True)
        rp_link = link_root / "rp_link"
        try:
            rp_link.symlink_to(real_rp, target_is_directory=True)
        except OSError:
            pytest.skip("Directory symlinks are not permitted in this environment.")

        assert BrArchivePacker.captures(rp_link / "entity/mob.entity.json")
        assert BrArchivePacker.capture(rp_link / "entity/mob.entity.json", b'{"ok":1}')
        assert BrArchivePacker.bake(real_rp) == 1
        assert (
            BrArchive(real_rp / "__brarchive/entity.brarchive").read("mob.entity.json")
            == b'{"ok":1}'
        )
