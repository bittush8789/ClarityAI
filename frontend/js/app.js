/**
 * ClarityAI - SPA Page Router & Upload Actions Coordinator
 */

const App = {
    selectedFile: null,
    currentTheme: "light",

    init() {
        // Initialize child views
        AnalysisView.init();
        HistoryView.init();
        
        this.setupNavigation();
        this.setupEnterLanding();
        this.setupDragAndDropUpload();
        this.setupThemeToggle();
        
        logger.info("ClarityAI application shell initialized successfully.");
    },

    /**
     * Handles switching views across our Single Page Application shell.
     * @param {string} viewName - Target view ID suffix (e.g. landing, dashboard, analysis, history)
     */
    switchView(viewName) {
        const sidebar = document.getElementById("sidebar");
        const header = document.getElementById("top-header");
        const breadcrumbTitle = document.getElementById("breadcrumb-title");
        
        // 1. Configure layout framing depending on landing vs dashboard pages
        if (viewName === "landing") {
            sidebar.classList.add("hidden");
            header.classList.add("hidden");
        } else {
            sidebar.classList.remove("hidden");
            header.classList.remove("hidden");
        }

        // Update breadcrumb title
        if (breadcrumbTitle) {
            breadcrumbTitle.textContent = viewName.charAt(0).toUpperCase() + viewName.slice(1);
        }
        
        // 2. Hide all page sections, and show the target section
        document.querySelectorAll(".view-section").forEach(sec => {
            if (sec.id === `view-${viewName}`) {
                sec.classList.remove("hidden");
                sec.classList.add("active");
                sec.style.animation = "fadeIn 0.35s ease-out";
            } else {
                sec.classList.remove("active");
                sec.classList.add("hidden");
            }
        });
        
        // 3. Highlight the active sidebar menu element
        document.querySelectorAll(".menu-item").forEach(item => {
            if (item.getAttribute("data-view") === viewName) {
                item.classList.add("active");
            } else {
                // Keep 'analysis' nested under the 'dashboard' active item
                if (viewName === "analysis" && item.getAttribute("data-view") === "dashboard") {
                    item.classList.add("active");
                } else {
                    item.classList.remove("active");
                }
            }
        });

        // Trigger history refresh if entering history view
        if (viewName === "history") {
            HistoryView.loadHistory();
        }
    },

    setupNavigation() {
        // Sidebar buttons click navigation
        const menuItems = document.querySelectorAll(".menu-item");
        menuItems.forEach(item => {
            item.addEventListener("click", () => {
                const targetView = item.getAttribute("data-view");
                this.switchView(targetView);
            });
        });
    },

    setupEnterLanding() {
        document.getElementById("btn-enter-dashboard").addEventListener("click", () => {
            this.switchView("dashboard");
        });
    },

    setupDragAndDropUpload() {
        const dropzone = document.getElementById("dropzone");
        const fileInput = document.getElementById("file-input");
        const previewContainer = document.getElementById("preview-container");
        const btnCancel = document.getElementById("btn-cancel-preview");
        const btnStart = document.getElementById("btn-start-analysis");
        
        // Clicks Dropzone triggers hidden native file pick dialog
        dropzone.addEventListener("click", () => fileInput.click());
        
        // Drag over highlighting classes
        ["dragenter", "dragover"].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.add("active");
            }, false);
        });
        
        ["dragleave", "drop"].forEach(eventName => {
            dropzone.addEventListener(eventName, (e) => {
                e.preventDefault();
                e.stopPropagation();
                dropzone.classList.remove("active");
            }, false);
        });
        
        // Handle Drop file drop
        dropzone.addEventListener("drop", (e) => {
            const dt = e.dataTransfer;
            const files = dt.files;
            if (files && files.length > 0) {
                this.handleFileSelected(files[0]);
            }
        });
        
        // Handle File pick select
        fileInput.addEventListener("change", (e) => {
            if (fileInput.files && fileInput.files.length > 0) {
                this.handleFileSelected(fileInput.files[0]);
            }
        });
        
        // Handle Cancel preview
        btnCancel.addEventListener("click", () => {
            this.resetUploadState();
        });
        
        // Handle start analysis submit
        btnStart.addEventListener("click", async () => {
            if (!this.selectedFile) return;
            
            // Disable actions during upload
            btnStart.disabled = true;
            btnStart.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Uploading Visual...';
            
            try {
                // 1. Upload to API
                const response = await ClarityAPI.uploadImage(this.selectedFile);
                
                // 2. Dispatch status pipeline polling
                AnalysisView.startAnalysis(response.image_id);
                
                // Reset upload card for next uploads
                this.resetUploadState();
            } catch (err) {
                alert(`Upload failed: ${err.message}`);
            } finally {
                btnStart.disabled = false;
                btnStart.innerHTML = '<i class="fa-solid fa-bolt"></i> Start AI Analysis';
            }
        });
    },

    handleFileSelected(file) {
        // Simple client-side validation check
        const allowedTypes = ["image/jpeg", "image/png", "image/webp"];
        if (!allowedTypes.includes(file.type)) {
            alert("Unsupported format. Please select a JPG, PNG, or WEBP file.");
            return;
        }
        
        if (file.size > 10 * 1024 * 1024) { // 10MB
            alert("File size exceeds 10MB. Please choose a smaller image.");
            return;
        }
        
        this.selectedFile = file;
        
        // Update DOM elements previews
        document.getElementById("preview-filename").textContent = file.name;
        document.getElementById("preview-filesize").textContent = this.formatBytes(file.size);
        
        // Show Image Preview using local blob URL
        const previewImg = document.getElementById("preview-img");
        previewImg.src = URL.createObjectURL(file);
        
        // Shift layout view card states
        document.getElementById("dropzone").classList.add("hidden");
        document.getElementById("preview-container").classList.remove("hidden");
    },

    resetUploadState() {
        this.selectedFile = null;
        document.getElementById("file-input").value = "";
        document.getElementById("dropzone").classList.remove("hidden");
        document.getElementById("preview-container").classList.add("hidden");
        document.getElementById("preview-img").src = "";
    },

    formatBytes(bytes, decimals = 2) {
        if (bytes === 0) return "0 Bytes";
        const k = 1024;
        const dm = decimals < 0 ? 0 : decimals;
        const sizes = ["Bytes", "KB", "MB", "GB"];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(dm)) + " " + sizes[i];
    },

    setupThemeToggle() {
        const toggleBtn = document.getElementById("theme-toggle");
        
        toggleBtn.addEventListener("click", () => {
            if (this.currentTheme === "light") {
                this.currentTheme = "dark";
                document.documentElement.setAttribute("data-theme", "dark");
                toggleBtn.innerHTML = '<i class="fa-solid fa-moon"></i>';
                toggleBtn.title = "Dark Theme Active";
            } else {
                this.currentTheme = "light";
                document.documentElement.removeAttribute("data-theme");
                toggleBtn.innerHTML = '<i class="fa-solid fa-sun"></i>';
                toggleBtn.title = "Light Theme Active";
            }
        });
    }
};

// Global simple logging helper for JS
const logger = {
    info: (...args) => console.log("[INFO]", ...args),
    error: (...args) => console.error("[ERROR]", ...args)
};

// Bootstrap application on window load
window.addEventListener("DOMContentLoaded", () => {
    App.init();
});
