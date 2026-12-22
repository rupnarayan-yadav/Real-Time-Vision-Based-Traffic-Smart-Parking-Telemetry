# Sample video feeds

Place CCTV `.mp4` files named `north-avenue.mp4` and `central-market.mp4` in this
directory, or change the `source` values in
`services/cv-worker/config/zones.json`. Video files are git-ignored.

Generate two synthetic test clips (OpenCV and NumPy are installed with the CV
worker requirements):

```powershell
python sample-videos\generate_mock_stream.py
```

The synthetic clips demonstrate camera ingestion and zone processing. They are
drawn scenes, not real CCTV footage; use the default Kafka mock-stream mode to
exercise realistic parking, congestion, and violation events without model
inference.
