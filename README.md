# Free City · 3D Demos & Storyforge

Tổng hợp các **demo 3D chạy trên trình duyệt** (Three.js, WebGL) và công cụ **Storyforge** — dựng video dọc có thuyết minh chạy hoàn toàn local. Không cần build, không cần server: mỗi demo là một file HTML mở trực tiếp bằng trình duyệt.

> Repo: <https://github.com/thanhtoan0306/gta3d-free-city>

---

## Mục lục

1. [Cấu trúc repo](#cấu-trúc-repo)
2. [Yêu cầu môi trường](#yêu-cầu-môi-trường)
3. [Các demo 3D](#các-demo-3d)
   - [gta3d.html — GTA: Free City](#gta3dhtml--gta-free-city)
   - [neon-city-3d.html — Neon City](#neon-city-3dhtml--neon-city)
   - [gta-demo.html — Neon District](#gta-demohtml--neon-district)
   - [cat-3d.html — Mèo 3D](#cat-3dhtml--mèo-3d)
   - [Các trang 2D khác](#các-trang-2d-khác)
4. [Storyforge (công cụ video local)](#storyforge-công-cụ-video-local)
5. [Kỹ thuật chung của các demo 3D](#kỹ-thuật-chung-của-các-demo-3d)
6. [Giới hạn & lưu ý](#giới-hạn--lưu-ý)

---

## Cấu trúc repo

```
.
├── gta3d.html              # GTA: Free City — demo 3D chính (Three.js + model free)
├── neon-city-3d.html       # Neon City — GTA-style 3D demo (bản neon)
├── gta-demo.html           # Neon District — 3D street sandbox
├── cat-3d.html             # Mèo 3D chuyển động (OrbitControls)
├── chu-meo-dem-dong.html   # Truyện chữ "Chú Mèo Đếm Đồng" (2D)
├── manga-meo-dem-dong.html # Bản manga của truyện trên (2D)
├── index.html              # Hello World (trang placeholder)
├── storyforge.py           # Backend Storyforge (Python, local)
├── RUN_STORYFORGE.bat      # Khởi động Storyforge trên Windows
├── requirements.txt        # Phụ thuộc Python
├── .gitignore
└── projects/               # Dữ liệu/output của Storyforge (mp4, wav, ass, json)
```

---

## Yêu cầu môi trường

| Thành phần | Chi tiết |
|---|---|
| Trình duyệt | Chrome/Edge/Firefox mới, có **WebGL 2** |
| Kết nối mạng | **Cần** để tải Three.js từ CDN (jsDelivr/unpkg) và model 3D free |
| GPU | Nên có GPU để render mượt; các demo có fallback khi offline |
| Python (cho Storyforge) | 3.12; `faster-whisper`, VieNeu-TTS v3 Turbo, imageio-ffmpeg |

Không có bước build. Mở file `.html` trực tiếp (`file://`) hoặc qua một static server bất kỳ.

---

## Các demo 3D

### gta3d.html — GTA: Free City

Demo 3D chính: mô phỏng một phân đoạn game lái xe trong thành phố.

**Model 3D miễn phí (tải trực tiếp từ mạng):**

| Mô hình | Nguồn | Ghi chú |
|---|---|---|
| Ferrari 458 (xe) | three.js examples (CC) | GLTFLoader + DRACO; tự chuẩn hoá kích thước, canh hướng +Z |
| Soldier (người đi bộ) | Mixamo (free) | Nhân bản bằng `SkeletonUtils.clone`, phát animation "Walk" |
| Thành phố, đường, vạch, đèn, cây | Procedural | Three.js + texture vẽ bằng Canvas 2D |

**Cơ chế gameplay:**
- Lái xe arcade: tăng tốc / phanh / **drift** (phanh tay), va chạm vật lý với toà nhà & xe khác.
- Người đi bộ trên vỉa hè; tông người → tăng mức truy nã.
- **Truy nã 5★**: cảnh sát xuất hiện, đuổi theo, nháy đèn; bị kẹp khi dừng lâu → "BỊ BẮT".
- **Nhiệm vụ**: 6 trạm vòng sáng xanh, cộng điểm + thưởng khi hoàn thành.
- HUD: minimap realtime, speedometer, gear, score; 3 góc camera; âm thanh động cơ WebAudio.
- Hỗ trợ **nút cảm ứng** cho mobile.

**Điều khiển:** `WASD` lái · `Space` drift · `C` đổi camera · `R` reset xe · `M` bật/tắt tiếng · `T` xoay model 180°.

**Fallback:** nếu không tải được model (offline) → tự chuyển sang xe/người dựng bằng hình khối, vẫn chơi được.

### neon-city-3d.html — Neon City

Bản GTA-style tông **neon**: importmap trỏ `three@0.160.0` và `three/addons/` qua jsDelivr; module script dùng `THREE` + addon. Cùng họ với `gta3d.html` nhưng nghiêng về thẩm mỹ neon về đêm.

### gta-demo.html — Neon District

"3D street sandbox" dùng `GLTFLoader` (three@0.160.0) — sandbox đường phố với model tải từ mạng.

### cat-3d.html — Mèo 3D

Mô hình mèo 3D chuyển động, dùng `OrbitControls` (three@0.160.0) để xoay/zoom quanh mô hình.

### Các trang 2D khác

- `chu-meo-dem-dong.html` — truyện chữ "Chú Mèo Đếm Đồng" (một trang HTML + CSS/JS).
- `manga-meo-dem-dong.html` — phiên bản manga của cùng câu chuyện.
- `index.html` — trang "Hello World" placeholder.

---

## Storyforge (công cụ video local)

Local-first, chạy trên `127.0.0.1`: biến một video nguồn thành **timeline dọc 720×1280 / 30fps** có thuyết minh, chỉnh sửa transcript và render MP4. Toàn bộ suy luận model & render ở máy local; browser không upload video ra internet.

**Chạy:** double-click `RUN_STORYFORGE.bat` → mở <http://127.0.0.1:8765>.

**Pipeline:**
1. Chọn video nguồn (MP4/MOV, ≤ 1.5 GB; nên giữ ~10 phút).
2. Nhận dạng speech offline bằng **Faster-Whisper Large-v3-Turbo**.
3. Chỉnh transcript, chọn **VieNeu Vietnamese TTS** hoặc giữ giọng/nhạc gốc.
4. Tải MP4 kết quả. (Voice cloning chưa expose trong bản này.)

**Ghi chú hiệu năng (máy tham chiếu Windows 11 / RTX 5060 8GB):** chạy CPU do thiếu CUDA/cuBLAS trong env hiện tại; sample 2:02 mất ~66s. ONNX TTS khởi tạo ~9s. Model cache offline: `mobiuslabsgmbh/faster-whisper-large-v3-turbo`, `pnnbao-ump/VieNeu-TTS-v3-Turbo`.

**Cài phụ thuộc (nếu thiếu):** `python -m pip install -r requirements.txt`. FFmpeg lấy qua `imageio-ffmpeg`.

Output & file dẫn xuất ghi vào `projects/` (json, ass, mp4, wav) và **không tự xoá** — hãy sao lưu trước khi dọn.

---

## Kỹ thuật chung của các demo 3D

- **Three.js** tải qua **importmap** từ CDN (jsDelivr/unpkg), không bundle.
- **WebGLRenderer** + `setAnimationLoop`; `PerspectiveCamera`; `Fog`; shader sky gradient.
- **Ánh sáng**: `HemisphereLight` + `DirectionalLight` có đổ bóng (PCFSoft, shadow camera 80×80 bám theo xe).
- **Texture thủ công** bằng Canvas 2D (nhựa đường, bê tông, cửa sổ toà nhà) → `CanvasTexture`, `SRGBColorSpace`.
- **Thành phố procedural**: lưới block, vỉa hè, toà nhà (Box + texture cửa sổ), vạch kẻ & đèn & cây dùng `InstancedMesh`.
- **Vật lý arcade**: tách vận tốc dọc/ngang, hệ số bám (grip), cản (drag), drift khi phanh tay; va chạm circle-vs-AABB cho toà nhà.
- **Model free**: `GLTFLoader` (+ `DRACOLoader` cho nén Draco), chuẩn hoá bounding-box, canh hướng; nhân bản skinned mesh bằng `SkeletonUtils`.
- **Âm thanh**: WebAudio oscillator sawtooth + lowpass, tần số theo tốc độ.
- **HUD**: DOM overlay (CSS `backdrop-filter`) + minimap vẽ Canvas 2D realtime.

---

## Giới hạn & lưu ý

- Các demo 3D **cần internet** để tải Three.js và model; offline sẽ dùng fallback hình khối.
- Model 3D free tuân theo giấy phép gốc (Ferrari: three.js examples CC; Soldier: Mixamo free).
- Storyforge không đảm bảo thời gian render cho video dài/máy đang tải nặng; không tái tạo y hệt motion graphics gốc và không kiểm chứng tính đúng sự kiện.
- `projects/` chứa file nhị phân lớn (mp4/wav) — cân nhắc dùng Git LFS nếu repo phình to.