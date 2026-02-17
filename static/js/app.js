/**
 * The Converter of All Converters — Main JavaScript
 *
 * Handles file selection, drag-and-drop, dynamic conversion loading,
 * AJAX form submission with progress feedback, and toast notifications.
 */

(function () {
  "use strict";

  // -- DOM References -------------------------------------------------------

  const $ = (sel) => document.querySelector(sel);
  const fileInput       = $("#file-input");
  const dropZone        = $("#drop-zone");
  const dropTitle       = $("#drop-title");
  const dropHint        = $("#drop-hint");
  const dropIcon        = $("#drop-icon");
  const fileInfo        = $("#file-info");
  const fileInfoIcon    = $("#file-info-icon");
  const fileInfoName    = $("#file-info-name");
  const fileInfoMeta    = $("#file-info-meta");
  const fileRemoveBtn   = $("#file-remove");
  const conversionSelect = $("#conversion");
  const submitBtn       = $("#submit-btn");
  const form            = $("#convert-form");
  const statusIndicator = $("#status-indicator");
  const statusText      = $("#status-text");
  const progressBar     = $("#progress-bar");
  const optionsPanel    = $("#options-panel");
  const statFormats     = $("#stat-formats");
  const toastContainer  = $("#toast-container");

  // Image preview elements
  const previewWrap     = $("#image-preview-wrap");
  const previewImg      = $("#image-preview");
  const previewReset    = $("#preview-reset");

  // -- Helpers --------------------------------------------------------------

  /** Extract file extension (lowercase, no dot). */
  function extOf(name) {
    const i = name.lastIndexOf(".");
    return i >= 0 ? name.slice(i + 1).toLowerCase() : "";
  }

  /** Format bytes into a human-readable string. */
  function formatSize(bytes) {
    if (bytes === 0) return "0 B";
    const units = ["B", "KB", "MB", "GB"];
    const i = Math.floor(Math.log(bytes) / Math.log(1024));
    return (bytes / Math.pow(1024, i)).toFixed(i > 0 ? 2 : 0) + " " + units[i];
  }

  /** Determine the file category based on extension. */
  function fileCategory(ext) {
    const audio = new Set(["mp3","wav","flac","aac","ogg","m4a","wma","opus","aiff"]);
    const video = new Set(["mp4","mkv","mov","webm","avi","wmv","flv","ts","m4v","ogv"]);
    const image = new Set(["png","jpg","jpeg","webp","bmp","tiff","tif","gif","ico","svg","ppm","heic","heif","avif"]);
    const doc   = new Set(["md","txt","html","htm","rtf","docx","odt","rst","tex","epub","pdf","csv"]);
    if (audio.has(ext)) return "audio";
    if (video.has(ext)) return "video";
    if (image.has(ext)) return "image";
    if (doc.has(ext))   return "document";
    return "unknown";
  }

  /** Get an emoji icon for a category. */
  function categoryIcon(cat) {
    return { audio: "🎵", video: "🎬", image: "🖼️", document: "📄", savefile: "🔐", unknown: "📎" }[cat] || "📎";
  }

  // -- Toast Notifications --------------------------------------------------

  function showToast(message, type = "info", duration = 4000) {
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    toast.textContent = message;
    toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.style.animation = "slideOut 0.3s var(--ease) forwards";
      setTimeout(() => toast.remove(), 300);
    }, duration);
  }

  // -- Status Management ----------------------------------------------------

  function setStatus(state, text) {
    statusIndicator.className = `status-indicator ${state}`;
    statusText.textContent = text;
  }

  // -- File Selection -------------------------------------------------------

  /** Currently selected files (kept in sync with the input). */
  let selectedFiles = [];

  function handleFilesSelected(files) {
    selectedFiles = Array.from(files);
    const count = selectedFiles.length;

    if (count === 0) { clearFile(); return; }

    const first = selectedFiles[0];
    const ext = extOf(first.name);
    const cat = fileCategory(ext);

    // Update drop zone
    dropZone.classList.add("has-file");
    if (count === 1) {
      dropTitle.textContent = "File selected";
      dropHint.textContent = "Drag more files or click to change";
    } else {
      dropTitle.textContent = `${count} files selected`;
      dropHint.textContent = "Drag more files or click to change";
    }

    // Show file info (primary file)
    fileInfo.classList.add("visible");
    fileInfoIcon.className = `file-info-icon ${cat}`;
    fileInfoIcon.textContent = categoryIcon(cat);
    if (count === 1) {
      fileInfoName.textContent = first.name;
      fileInfoMeta.textContent = `${formatSize(first.size)}  •  .${ext || "?"}  •  ${cat}`;
    } else {
      const totalSize = selectedFiles.reduce((s, f) => s + f.size, 0);
      fileInfoName.textContent = `${first.name}  (+${count - 1} more)`;
      fileInfoMeta.textContent = `${formatSize(totalSize)} total  •  .${ext || "?"}  •  ${count} files`;
    }

    // Show live image preview for single image
    if (count === 1 && cat === "image" && first.type.startsWith("image/")) {
      const url = URL.createObjectURL(first);
      previewImg.onload = () => { previewWrap.classList.add("visible"); };
      previewImg.src = url;
      updatePreviewFilters();
    } else {
      hidePreview();
    }

    // Load conversions based on the first file's extension
    if (ext) {
      setStatus("working", "Loading conversion options…");
      loadConversions(ext);
    } else {
      setStatus("error", "File has no extension.");
      conversionSelect.innerHTML = '<option value="">No extension detected</option>';
      conversionSelect.disabled = true;
      submitBtn.disabled = true;
    }
  }

  /** Backwards-compatible single-file handler (called internally). */
  function handleFileSelected(file) {
    handleFilesSelected([file]);
  }

  function hidePreview() {
    previewWrap.classList.remove("visible");
    if (previewImg.src) {
      URL.revokeObjectURL(previewImg.src);
      previewImg.src = "";
    }
    previewImg.style.filter = "";
    previewImg.style.transform = "";
  }

  function clearFile() {
    selectedFiles = [];
    fileInput.value = "";
    dropZone.classList.remove("has-file");
    dropTitle.textContent = "Drag & drop your file(s) here";
    dropHint.textContent = "or click anywhere to browse • supports multiple files";
    dropIcon.textContent = "📂";
    fileInfo.classList.remove("visible");
    conversionSelect.innerHTML = '<option value="">Upload a file first</option>';
    conversionSelect.disabled = true;
    submitBtn.disabled = true;
    optionsPanel.classList.remove("visible");
    hidePreview();
    setStatus("idle", "Waiting for file…");
  }

  // -- Conversion Loading ---------------------------------------------------

  async function loadConversions(ext) {
    conversionSelect.innerHTML = '<option value="">Loading…</option>';
    conversionSelect.disabled = true;
    submitBtn.disabled = true;

    try {
      const res = await fetch(`/api/conversions?ext=${encodeURIComponent(ext)}`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const list = await res.json();

      if (!list.length) {
        conversionSelect.innerHTML = `<option value="">No conversions for .${ext}</option>`;
        setStatus("error", `No converter registered for .${ext} files.`);
        return;
      }

      // Group by category
      const groups = {};
      list.forEach((c) => {
        const g = c.category || "other";
        if (!groups[g]) groups[g] = [];
        groups[g].push(c);
      });

      let html = '<option value="">Choose a conversion…</option>';
      for (const [cat, items] of Object.entries(groups)) {
        html += `<optgroup label="${cat.charAt(0).toUpperCase() + cat.slice(1)}">`;
        items.forEach((c) => {
          html += `<option value="${c.key}" data-category="${c.category}" data-engine="${c.engine}" data-ext="${c.output_ext}">${c.label}  (.${c.output_ext})</option>`;
        });
        html += "</optgroup>";
      }
      conversionSelect.innerHTML = html;
      conversionSelect.disabled = false;
      setStatus("ready", `${list.length} conversion(s) available for .${ext}`);

      // Update stat
      if (statFormats) statFormats.textContent = list.length;
    } catch (err) {
      conversionSelect.innerHTML = '<option value="">Error loading options</option>';
      setStatus("error", "Failed to load conversions.");
      showToast("Failed to load conversion options", "error");
    }
  }

  // -- Conversion Selection -------------------------------------------------

  conversionSelect.addEventListener("change", () => {
    const val = conversionSelect.value;
    submitBtn.disabled = !val || !selectedFiles.length;

    // Show/hide options panel based on selected conversion
    const opt = conversionSelect.selectedOptions[0];
    const category = opt?.dataset?.category || "";
    const key = val || "";

    const isAudio = category === "audio" || key.includes("mp3") || key.includes("aac") || key.includes("opus") || key.includes("wma");
    const isVideo = category === "video" || key.includes("mp4") || key.includes("webm") || key.includes("mkv") || key.includes("mov") || key.includes("ts");
    const isImage = category === "image";
    const outExt = opt?.dataset?.ext || "";

    const audioOpts = $("#audio-options");
    const videoOpts = $("#video-options");
    const imageOpts = $("#image-options");
    const fmtOpts   = $("#fmt-options");

    if (isAudio || isVideo || isImage) {
      optionsPanel.classList.add("visible");
      if (audioOpts) audioOpts.style.display = isAudio ? "" : "none";
      if (videoOpts) videoOpts.style.display = isVideo ? "" : "none";
      if (imageOpts) imageOpts.style.display = isImage ? "" : "none";

      // Show format-specific options
      if (isImage && fmtOpts) {
        const fmtGroups = fmtOpts.querySelectorAll(".fmt-opt");
        let anyVisible = false;
        fmtGroups.forEach((el) => {
          const formats = (el.dataset.formats || "").split(",");
          const show = formats.some((f) => f.trim() === outExt);
          el.style.display = show ? "flex" : "none";
          if (show) anyVisible = true;
        });
        fmtOpts.style.display = anyVisible ? "" : "none";
      } else if (fmtOpts) {
        fmtOpts.style.display = "none";
      }
    } else {
      optionsPanel.classList.remove("visible");
      if (audioOpts) audioOpts.style.display = "none";
      if (videoOpts) videoOpts.style.display = "none";
      if (imageOpts) imageOpts.style.display = "none";
      if (fmtOpts)   fmtOpts.style.display = "none";
    }
  });

  // -- Drag & Drop ----------------------------------------------------------

  ["dragenter", "dragover"].forEach((ev) =>
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.add("dragging");
    })
  );

  ["dragleave", "drop"].forEach((ev) =>
    dropZone.addEventListener(ev, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.remove("dragging");
    })
  );

  dropZone.addEventListener("drop", (e) => {
    const files = e.dataTransfer.files;
    if (!files || !files.length) return;
    const dt = new DataTransfer();
    for (const f of files) dt.items.add(f);
    fileInput.files = dt.files;
    handleFilesSelected(files);
  });

  dropZone.addEventListener("click", () => fileInput.click());

  fileInput.addEventListener("change", (e) => {
    const files = e.target.files;
    if (files && files.length) handleFilesSelected(files);
  });

  fileRemoveBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    clearFile();
  });

  // -- Form Submission (AJAX) -----------------------------------------------

  form.addEventListener("submit", async (e) => {
    e.preventDefault();

    if (!selectedFiles.length || !conversionSelect.value) return;

    const isBatch = selectedFiles.length > 1;
    const endpoint = isBatch ? "/convert-batch" : "/convert";

    // Build FormData — for batch, append each file under the same key
    const formData = new FormData(form);
    // Remove existing file entries (the input may not reflect selectedFiles)
    formData.delete("file");
    for (const f of selectedFiles) {
      formData.append("file", f);
    }

    // UI feedback
    submitBtn.classList.add("loading");
    submitBtn.disabled = true;
    const label = isBatch ? `Converting ${selectedFiles.length} files…` : "Converting… this may take a moment.";
    setStatus("working", label);
    progressBar.classList.add("visible", "indeterminate");

    try {
      const res = await fetch(endpoint, {
        method: "POST",
        body: formData,
      });

      progressBar.classList.remove("indeterminate");

      if (!res.ok) {
        let msg = `HTTP ${res.status}`;
        const text = await res.text();
        try {
          const json = JSON.parse(text);
          if (json.error) msg = json.error;
        } catch (_) {
          if (text) msg = text;
        }
        throw new Error(msg);
      }

      // Get filename from Content-Disposition header
      const disposition = res.headers.get("Content-Disposition") || "";
      const match = disposition.match(/filename="?([^";\n]+)"?/);
      const filename = match ? match[1] : "converted-file";

      // Download the file
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);

      // Update progress bar to 100%
      const fill = progressBar.querySelector(".progress-fill");
      if (fill) fill.style.width = "100%";

      setStatus("done", `Converted successfully! Downloaded ${filename}`);
      showToast(`Download started: ${filename}`, "success");
    } catch (err) {
      const detail = err.message || "Unknown error";
      setStatus("error", detail);
      showToast("Conversion failed: " + detail, "error", 8000);
    } finally {
      submitBtn.classList.remove("loading");
      submitBtn.disabled = false;
      setTimeout(() => {
        progressBar.classList.remove("visible", "indeterminate");
        const fill = progressBar.querySelector(".progress-fill");
        if (fill) fill.style.width = "0%";
      }, 3000);
    }
  });

  // -- Initial State --------------------------------------------------------

  setStatus("idle", "Waiting for file…");

  // -- Range Slider Live Values -------------------------------------------
  const rangeSliders = [
    { id: "brightness",  display: "brightness-val",  fmt: (v) => (v / 100).toFixed(2) },
    { id: "contrast",    display: "contrast-val",    fmt: (v) => (v / 100).toFixed(1) },
    { id: "saturation",  display: "saturation-val",  fmt: (v) => (v / 100).toFixed(1) },
    { id: "gamma",       display: "gamma-val",       fmt: (v) => (v / 100).toFixed(1) },
    { id: "blur",        display: "blur-val",        fmt: (v) => v == 0 ? "off" : v },
    { id: "sharpen",     display: "sharpen-val",     fmt: (v) => v == 0 ? "off" : v },
    { id: "noise",       display: "noise-val",       fmt: (v) => v == 0 ? "off" : v },
    { id: "posterize",   display: "posterize-val",   fmt: (v) => v == 0 ? "off" : v + " levels" },
    { id: "pixelate",    display: "pixelate-val",    fmt: (v) => v == 0 ? "off" : v + "x" },
  ];

  rangeSliders.forEach(({ id, display, fmt }) => {
    const input = $(`#${id}`);
    const label = $(`#${display}`);
    if (!input || !label) return;
    // Set initial
    label.textContent = fmt(input.value);
    input.addEventListener("input", () => {
      label.textContent = fmt(input.value);
      updatePreviewFilters();
    });
  });

  // Wire checkboxes to preview
  ["grayscale", "sepia", "invert"].forEach((id) => {
    const cb = $(`#${id}`);
    if (cb) cb.addEventListener("change", updatePreviewFilters);
  });

  // Wire rotate and flip selects to preview
  ["rotate", "flip"].forEach((id) => {
    const sel = $(`#${id}`);
    if (sel) sel.addEventListener("change", updatePreviewFilters);
  });

  // -- Live Preview (CSS filters) ------------------------------------------

  function updatePreviewFilters() {
    if (!previewImg.src || !previewWrap.classList.contains("visible")) return;

    const brightness  = (parseInt($("#brightness")?.value || 0, 10) / 100) + 1; // CSS: 1 = normal
    const contrast    = parseInt($("#contrast")?.value || 100, 10) / 100;
    const saturation  = parseInt($("#saturation")?.value || 100, 10) / 100;
    const blur        = parseFloat($("#blur")?.value || 0);
    const grayscale   = $("#grayscale")?.checked ? 1 : 0;
    const sepia       = $("#sepia")?.checked ? 1 : 0;
    const invert      = $("#invert")?.checked ? 1 : 0;

    const filters = [
      `brightness(${brightness})`,
      `contrast(${contrast})`,
      `saturate(${saturation})`,
      blur > 0 ? `blur(${Math.min(blur, 10)}px)` : "",
      grayscale ? "grayscale(1)" : "",
      sepia ? "sepia(1)" : "",
      invert ? "invert(1)" : "",
    ].filter(Boolean).join(" ");

    previewImg.style.filter = filters;

    // Transform: rotate + flip
    const rotate = parseInt($("#rotate")?.value || 0, 10);
    const flip   = $("#flip")?.value || "none";
    const transforms = [];
    if (rotate)        transforms.push(`rotate(${rotate}deg)`);
    if (flip === "h")  transforms.push("scaleX(-1)");
    if (flip === "v")  transforms.push("scaleY(-1)");
    previewImg.style.transform = transforms.join(" ");
  }

  // Reset button
  if (previewReset) {
    previewReset.addEventListener("click", () => {
      // Reset all image controls to defaults
      const defaults = {
        brightness: 0, contrast: 100, saturation: 100, gamma: 100,
        blur: 0, sharpen: 0, noise: 0, posterize: 0, pixelate: 0,
        width: 0, height: 0,
      };
      for (const [id, val] of Object.entries(defaults)) {
        const el = $(`#${id}`);
        if (el) el.value = val;
      }
      // Reset selects
      ["rotate", "flip", "crop_aspect"].forEach((id) => {
        const el = $(`#${id}`);
        if (el) el.selectedIndex = 0;
      });
      // Reset format opts
      ["png_compression", "jpeg_subsampling", "webp_lossless", "webp_preset",
       "tiff_compression", "gif_colors", "gif_dither"].forEach((id) => {
        const el = $(`#${id}`);
        if (el) el.selectedIndex = 0;
      });
      // Uncheck toggles
      ["grayscale", "sepia", "invert", "vignette"].forEach((id) => {
        const el = $(`#${id}`);
        if (el) el.checked = false;
      });
      // Update labels
      rangeSliders.forEach(({ id, display, fmt }) => {
        const input = $(`#${id}`);
        const label = $(`#${display}`);
        if (input && label) label.textContent = fmt(input.value);
      });
      updatePreviewFilters();
      showToast("All settings reset", "info", 2000);
    });
  }

  // Transform range slider values before form submission so the backend
  // receives the actual float values (e.g. contrast 1.5 not 150).
  form.addEventListener("formdata", (e) => {
    const fd = e.formData;
    // Brightness: -100..100 -> -1.0..1.0
    const b = fd.get("brightness");
    if (b !== null) fd.set("brightness", (parseFloat(b) / 100).toFixed(3));
    // Contrast: 0..300 -> 0.0..3.0
    const c = fd.get("contrast");
    if (c !== null) fd.set("contrast", (parseFloat(c) / 100).toFixed(2));
    // Saturation: 0..300 -> 0.0..3.0
    const s = fd.get("saturation");
    if (s !== null) fd.set("saturation", (parseFloat(s) / 100).toFixed(2));
    // Gamma: 10..500 -> 0.1..5.0
    const g = fd.get("gamma");
    if (g !== null) fd.set("gamma", (parseFloat(g) / 100).toFixed(2));
  });

  // Load total conversions count for stats
  fetch("/api/conversions")
    .then((r) => r.json())
    .then((list) => {
      const total = $("#stat-total");
      if (total) total.textContent = list.length;

      const engines = new Set(list.map((c) => c.engine));
      const engEl = $("#stat-engines");
      if (engEl) engEl.textContent = engines.size;
    })
    .catch(() => {});
})();
