# External data archive

The Git repository intentionally excludes recorded bags, exported point
clouds, generated results, machine audits, credentials, and recovery images.
A fresh workstation therefore needs a separately controlled data archive for
reproducing physical experiments and completing hardware handover.

## Recommended layout

```text
go2-handover-YYYY-MM-DD/
  README.md
  MANIFEST.sha256
  inventory.csv
  rosbags.csv
  data/
    rosbags/
    lidar-perception/
  handover/
    reports/
    presentation-source/
    working-tree/
```

`README.md` is the human entry point. It should identify the owner, access
classification, source repository commits, archive creation date, and the
relationship between each raw bag, exported session, reference result, and
reported figure. It must also flag recordings of people or sensitive spaces.

Preserve raw inputs even when derived exports are included. Exact exported
PCDs and reference tracks are valuable for reproducing reported results, but
they do not replace the source bag. Rebuildable virtual environments, Docker
layers, editor caches, package caches, and generated dependency directories do
not belong in the archive.

## Catalogue and verify

The catalogue helper uses only the Python standard library. It hashes every
payload file, checks each SQLite bag without modifying it, and records topic
types, message counts, and timestamp bounds.

```bash
python3 scripts/catalog_data_archive.py /path/to/go2-handover-YYYY-MM-DD
python3 scripts/catalog_data_archive.py --verify /path/to/go2-handover-YYYY-MM-DD
```

Run verification again against the transferred copy, not only the local
staging folder. A successful upload is not evidence that every large file
arrived intact.

## Access and retention

LiDAR recordings reveal building geometry and may capture people moving
through a space. Keep the archive in a lab-controlled location with an explicit
owner and retention decision. Store passwords, private keys, robot account
credentials, and decrypted Ansible vault data in the lab credential system,
not beside research data.

The public repository may document stable session names and reproduction
commands, but it must not contain private storage links or assume that every
reader can access the archive.
