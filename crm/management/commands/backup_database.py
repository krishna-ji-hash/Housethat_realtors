import shutil
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Copy the current database file (and optionally media) into backups/. Never deletes records."

    def add_arguments(self, parser):
        parser.add_argument("--keep", type=int, default=14, help="Number of dated backups to retain.")
        parser.add_argument("--media", action="store_true", help="Also copy MEDIA_ROOT into a dated folder.")

    def handle(self, *args, **options):
        backup_root = Path(settings.BASE_DIR) / "backups"
        backup_root.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = backup_root / stamp
        dest.mkdir()

        db = settings.DATABASES["default"]
        engine = db.get("ENGINE", "")
        if "sqlite" in engine:
            source = Path(str(db.get("NAME") or ""))
            if not str(source) or str(source) == ":memory:" or not source.exists():
                (dest / "README.txt").write_text(
                    "SQLite database file was not copied because it is in-memory or missing.\n",
                    encoding="utf-8",
                )
                self.stdout.write(self.style.WARNING("SQLite file was not copied (in-memory or missing)."))
            else:
                shutil.copy2(source, dest / source.name)
                self.stdout.write(self.style.SUCCESS(f"Copied SQLite database to {dest / source.name}"))
        else:
            note = dest / "README.txt"
            note.write_text(
                "This project is using a server database. Use the host's pg_dump (or equivalent) "
                "and copy the dump file into this folder. Application records were not deleted.\n"
                f"ENGINE={engine}\nNAME={db.get('NAME')}\nHOST={db.get('HOST', '')}\n",
                encoding="utf-8",
            )
            self.stdout.write(self.style.WARNING(
                "Non-SQLite database: wrote backup instructions only. Run pg_dump on the host."
            ))

        if options["media"]:
            media = Path(settings.MEDIA_ROOT)
            if media.exists():
                shutil.copytree(media, dest / "media", dirs_exist_ok=True)
                self.stdout.write(self.style.SUCCESS(f"Copied media into {dest / 'media'}"))

        keep = max(1, options["keep"])
        folders = sorted([p for p in backup_root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)
        for old in folders[keep:]:
            shutil.rmtree(old, ignore_errors=True)
        self.stdout.write(f"Retention: kept the {min(keep, len(folders))} most recent backup folders.")
