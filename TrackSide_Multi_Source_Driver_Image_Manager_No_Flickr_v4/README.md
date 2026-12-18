# TrackSide Multi-Source Driver Image Manager

Read `README_MULTI_SOURCE_DRIVER_IMAGE_MANAGER.md` for complete setup and safety instructions.

Quick start from Git Bash at `C:\F1`:

```bash
cd /c/F1
./env/Scripts/python.exe -m pip install -r requirements-image-manager.txt
export TRACKSIDE_CONTACT="https://github.com/YOUR_ACCOUNT/YOUR_TRACKSIDE_REPO/issues"
./env/Scripts/python.exe backend/tools/multi_source_driver_image_manager.py discover --limit-drivers 1 --per-provider 8 --candidates-per-slot 4 --minimum-hosts 2 --delay 1.2
```

Replace the contact placeholder with a real public project issue URL or an email address you control. Review `data/driver_image_manager/discovery_report.csv` and `review_candidates.html`. The report includes raw/accepted counts for each provider and all queries attempted. Discovery does not download or modify any existing image files or Firestore data.
