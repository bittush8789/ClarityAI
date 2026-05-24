/**
 * ClarityAI - Analysis & Chat View Controller
 */

const AnalysisView = {
    activeImageId: null,
    pollingInterval: null,
    activeObjects: [], // Stores current bounding box objects

    init() {
        this.setupTabNavigation();
        this.setupChatForm();
        this.setupOCRClipboard();
        this.setupObjectOverlayToggle();
        
        // Automatically redraw canvas overlays on window resize to ensure responsiveness
        window.addEventListener("resize", () => {
            this.drawOverlays();
        });
    },

    /**
     * Initializes a new polling sequence for a newly uploaded image.
     * @param {string} imageId - UUID of the image.
     */
    startAnalysis(imageId) {
        this.activeImageId = imageId;
        
        // 1. Set routing view
        App.switchView("analysis");
        
        // 2. Adjust visibility states - Show grid and loading overlay immediately
        document.getElementById("analysis-grid").classList.remove("hidden");
        document.getElementById("analysis-loading-state").style.display = "flex";
        document.getElementById("analysis-tabs-container").style.display = "none";
        
        // 3. Clear old overlay canvas and inputs
        this.resetAnalysisPanels();
        
        // 4. Set visual preview in the main analysis visual instantly (local preview)
        const previewImg = document.getElementById("preview-img");
        const mainImg = document.getElementById("analysis-main-img");
        if (previewImg && previewImg.src) {
            mainImg.src = previewImg.src;
        }
        
        // 5. Begin status polling
        this.pollAnalysisStatus();
    },

    /**
     * Periodically queries status until completion or failure.
     */
    pollAnalysisStatus() {
        if (this.pollingInterval) clearInterval(this.pollingInterval);
        
        const poll = async () => {
            try {
                const data = await ClarityAPI.getAnalysisStatus(this.activeImageId);
                
                // Update step checkboxes depending on state
                this.updateLoadingCheckmarks(data.status);
                
                if (data.status === "completed") {
                    clearInterval(this.pollingInterval);
                    this.renderAnalysisResults(data);
                } else if (data.status === "failed") {
                    clearInterval(this.pollingInterval);
                    alert(`AI cognitive analysis pipeline failed: ${data.error_message || "Unknown server error."}`);
                    App.switchView("dashboard");
                }
            } catch (err) {
                logger.error("Error polling status:", err);
            }
        };
        
        poll(); // Immediate call
        this.pollingInterval = setInterval(poll, 2000); // Poll every 2 seconds
    },

    updateLoadingCheckmarks(status) {
        const stepCaption = document.getElementById("step-caption");
        const stepObjects = document.getElementById("step-objects");
        const stepOcr = document.getElementById("step-ocr");
        const stepGroq = document.getElementById("step-groq");
        
        if (status === "pending") {
            stepCaption.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Captioning pipeline queued';
            stepObjects.innerHTML = '<i class="fa-solid fa-circle-minus"></i> Object detection waiting';
            stepOcr.innerHTML = '<i class="fa-solid fa-circle-minus"></i> OCR text extraction waiting';
            stepGroq.innerHTML = '<i class="fa-solid fa-circle-minus"></i> Groq scene reasoning waiting';
        } else if (status === "processing") {
            stepCaption.innerHTML = '<i class="fa-solid fa-circle-check text-green" style="color: var(--color-success)"></i> Captioning pipeline complete';
            stepObjects.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Detecting scene objects...';
            stepOcr.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Parsing image characters...';
            stepGroq.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Waiting for Groq reasoning...';
        }
    },

    /**
     * Renders analysis values once pipeline is fully complete.
     */
    renderAnalysisResults(data) {
        document.getElementById("analysis-loading-state").style.display = "none";
        const tabsContainer = document.getElementById("analysis-tabs-container");
        tabsContainer.style.display = "flex";
        tabsContainer.style.animation = "fadeIn 0.5s ease-out";
        
        // 1. Populate visual details from the dynamic backend image url
        const mainImg = document.getElementById("analysis-main-img");
        if (data.image_url) {
            mainImg.src = `${window.location.origin}${data.image_url}`;
        }
        
        mainImg.onerror = () => {
            // Keep local preview image src if the backend server endpoint fails to load
            const previewImg = document.getElementById("preview-img");
            if (previewImg && previewImg.src && mainImg.src !== previewImg.src) {
                mainImg.src = previewImg.src;
            }
        };

        // Captions
        document.getElementById("analysis-caption-short").textContent = data.short_caption || "No caption generated.";
        document.getElementById("analysis-caption-detailed").textContent = data.detailed_caption || "No description generated.";
        
        // 2. Tab 1: Overview Markdown Explanation
        const explanationHtml = this.formatExplanationMarkdown(data.detailed_explanation);
        document.getElementById("analysis-explanation-body").innerHTML = explanationHtml;
        
        // 3. Tab 2: OCR Extracted Text
        document.getElementById("analysis-ocr-body").textContent = data.ocr_text || "[No printed text recognized]";
        
        // 4. Tab 3: Detected Objects pills
        const objectsGrid = document.getElementById("analysis-objects-grid");
        objectsGrid.innerHTML = "";
        
        this.activeObjects = data.objects_with_boxes || [];
        
        if (data.objects_detected && data.objects_detected.length > 0) {
            data.objects_detected.forEach(obj => {
                const card = document.createElement("div");
                card.className = "object-card";
                card.innerHTML = `<i class="fa-solid fa-cube text-primary"></i> <div class="mt-1">${obj.capitalize()}</div>`;
                objectsGrid.appendChild(card);
            });
            
            // Build overlay pills on image
            const overlayList = document.getElementById("object-overlay-list");
            overlayList.innerHTML = "";
            data.objects_detected.forEach(obj => {
                const pill = document.createElement("span");
                pill.className = "object-overlay-pill";
                pill.textContent = obj.capitalize();
                overlayList.appendChild(pill);
            });
            
            // Enable bounding box overlays by default for premium visual WOW effect
            const toggleBtn = document.getElementById("btn-toggle-objects");
            if (toggleBtn) {
                toggleBtn.classList.add("active");
            }
            const overlayContainer = document.getElementById("object-overlay-list");
            if (overlayContainer) {
                overlayContainer.classList.remove("hidden");
            }
            
            // Draw boxes once image finishes loading, or immediately if already loaded
            mainImg.onload = () => {
                this.drawOverlays();
            };
            if (mainImg.complete) {
                this.drawOverlays();
            }
        } else {
            objectsGrid.innerHTML = '<div class="history-empty-state"><i class="fa-solid fa-circle-minus"></i><span>No items recognized.</span></div>';
            document.getElementById("object-overlay-list").innerHTML = '<span class="object-overlay-pill">No items overlayed</span>';
            
            // Clear canvas bounding boxes
            this.drawOverlays();
        }
        
        // Switch back to Overview Tab by default
        this.switchTab("tab-overview");
    },

    /**
     * Renders normalized DETR bounding boxes on a synchronized overlay canvas
     */
    drawOverlays() {
        const canvas = document.getElementById("analysis-canvas");
        const img = document.getElementById("analysis-main-img");
        
        if (!canvas || !img) return;
        
        // Clear canvas if overlays are toggled off or there are no active bounding boxes
        const toggleBtn = document.getElementById("btn-toggle-objects");
        const isOverlayVisible = toggleBtn && toggleBtn.classList.contains("active");
        
        if (!isOverlayVisible || !this.activeObjects || this.activeObjects.length === 0) {
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            return;
        }

        if (!img.complete || img.naturalWidth === 0) {
            return; // Wait for image to fully load in DOM to obtain natural dimensions
        }

        const ctx = canvas.getContext('2d');
        
        // Match internal canvas buffer resolution to layout client CSS resolution to prevent scaling offsets
        const displayWidth = canvas.clientWidth;
        const displayHeight = canvas.clientHeight;
        
        if (canvas.width !== displayWidth || canvas.height !== displayHeight) {
            canvas.width = displayWidth;
            canvas.height = displayHeight;
        }
        
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        
        // Compute exact object-fit: contain scaling and coordinate offsets of visual elements
        const imgRatio = img.naturalWidth / img.naturalHeight;
        const containerRatio = displayWidth / displayHeight;
        
        let renderWidth, renderHeight, xOffset, yOffset;
        
        if (imgRatio > containerRatio) {
            // Image is wider than container, bounds limited by width
            renderWidth = displayWidth;
            renderHeight = displayWidth / imgRatio;
            xOffset = 0;
            yOffset = (displayHeight - renderHeight) / 2;
        } else {
            // Image is taller than container, bounds limited by height
            renderHeight = displayHeight;
            renderWidth = displayHeight * imgRatio;
            xOffset = (displayWidth - renderWidth) / 2;
            yOffset = 0;
        }
        
        // Draw the premium boxes
        this.activeObjects.forEach(obj => {
            const box = obj.box; // [xmin, ymin, xmax, ymax]
            if (!box || box.length !== 4) return;
            
            // Map relative normalized boxes coordinates [0.0 - 1.0] to canvas dimensions
            const xmin = xOffset + box[0] * renderWidth;
            const ymin = yOffset + box[1] * renderHeight;
            const xmax = xOffset + box[2] * renderWidth;
            const ymax = yOffset + box[3] * renderHeight;
            const width = xmax - xmin;
            const height = ymax - ymin;
            
            // Stroke premium border box
            ctx.strokeStyle = 'hsl(256, 100%, 56%)'; // Indigo accent
            ctx.lineWidth = 2.5;
            ctx.lineJoin = 'round';
            
            // Soft shadow outline for high contrast
            ctx.shadowColor = 'rgba(0, 0, 0, 0.4)';
            ctx.shadowBlur = 4;
            ctx.strokeRect(xmin, ymin, width, height);
            
            // Reset shadow to draw text sharply
            ctx.shadowBlur = 0;
            
            // Premium text tag design
            const labelText = `${obj.label.toUpperCase()} (${Math.round(obj.score * 100)}%)`;
            ctx.font = 'bold 11px Inter, sans-serif';
            const textWidth = ctx.measureText(labelText).width;
            const textHeight = 14;
            
            // Label tag background container
            ctx.fillStyle = 'hsl(256, 100%, 56%)';
            ctx.fillRect(xmin - 1.25, ymin - textHeight - 2, textWidth + 10, textHeight + 2);
            
            // Label text
            ctx.fillStyle = '#FFFFFF';
            ctx.fillText(labelText, xmin + 4, ymin - 5);
        });
    },

    /**
     * Parses simple markdown lines into clean HTML tags for display.
     */
    formatExplanationMarkdown(text) {
        if (!text) return "<p>No explanation details provided.</p>";
        
        // Extremely robust parsing for simple markdown headings and list elements
        let lines = text.split("\n");
        let html = "";
        
        lines.forEach(line => {
            line = line.trim();
            if (!line) return;
            
            if (line.startsWith("###")) {
                html += `<h3>${line.replace("###", "").trim()}</h3>`;
            } else if (line.startsWith("##")) {
                html += `<h3>${line.replace("##", "").trim()}</h3>`;
            } else if (line.startsWith("#")) {
                html += `<h3>${line.replace("#", "").trim()}</h3>`;
            } else if (line.startsWith("-") || line.startsWith("*")) {
                html += `<ul><li>${line.slice(1).trim()}</li></ul>`;
            } else {
                html += `<p>${line}</p>`;
            }
        });
        
        return html;
    },

    setupTabNavigation() {
        const tabButtons = document.querySelectorAll(".tab-btn");
        tabButtons.forEach(btn => {
            btn.addEventListener("click", () => {
                const targetTab = btn.getAttribute("data-tab");
                this.switchTab(targetTab);
            });
        });
    },

    switchTab(tabId) {
        // Toggle Active buttons
        document.querySelectorAll(".tab-btn").forEach(btn => {
            if (btn.getAttribute("data-tab") === tabId) {
                btn.classList.add("active");
            } else {
                btn.classList.remove("active");
            }
        });
        
        // Toggle panes
        document.querySelectorAll(".tab-pane").forEach(pane => {
            if (pane.id === tabId) {
                pane.classList.add("active");
            } else {
                pane.classList.remove("active");
            }
        });
    },

    setupChatForm() {
        const form = document.getElementById("chat-typing-form");
        const input = document.getElementById("chat-input");
        
        form.addEventListener("submit", async (e) => {
            e.preventDefault();
            const messageText = input.value.trim();
            if (!messageText) return;
            
            // 1. Add User message bubble
            this.appendChatMessage("user", messageText);
            input.value = "";
            
            // Show typing indicator or disable button
            const sendBtn = document.getElementById("btn-chat-send");
            sendBtn.disabled = true;
            sendBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i>';
            
            try {
                // 2. Fetch AI response
                const result = await ClarityAPI.chatWithImage(this.activeImageId, messageText);
                
                // 3. Add Assistant response bubble
                this.appendChatMessage("assistant", result.response);
            } catch (err) {
                this.appendChatMessage("assistant", `⚠️ Error sending query: ${err.message}`);
            } finally {
                sendBtn.disabled = false;
                sendBtn.innerHTML = '<i class="fa-solid fa-paper-plane"></i>';
            }
        });
    },

    appendChatMessage(role, text) {
        const chatLog = document.getElementById("chat-history-log");
        const messageDiv = document.createElement("div");
        messageDiv.className = `chat-message ${role}`;
        
        const avatarIcon = role === "assistant" ? "fa-wand-magic-sparkles" : "fa-user-astronaut";
        
        messageDiv.innerHTML = `
            <div class="chat-msg-avatar"><i class="fa-solid ${avatarIcon}"></i></div>
            <div class="chat-msg-bubble">${text}</div>
        `;
        
        chatLog.appendChild(messageDiv);
        
        // Smooth scroll to bottom
        chatLog.scrollTo({
            top: chatLog.scrollHeight,
            behavior: "smooth"
        });
    },

    setupOCRClipboard() {
        const copyBtn = document.getElementById("btn-copy-ocr");
        copyBtn.addEventListener("click", () => {
            const textContent = document.getElementById("analysis-ocr-body").textContent;
            navigator.clipboard.writeText(textContent).then(() => {
                const originalText = copyBtn.innerHTML;
                copyBtn.innerHTML = '<i class="fa-solid fa-check"></i> Copied!';
                setTimeout(() => {
                    copyBtn.innerHTML = originalText;
                }, 2000);
            }).catch(err => {
                alert("Failed to copy text: " + err);
            });
        });
    },

    setupObjectOverlayToggle() {
        const toggleBtn = document.getElementById("btn-toggle-objects");
        const overlayList = document.getElementById("object-overlay-list");
        
        toggleBtn.addEventListener("click", () => {
            overlayList.classList.toggle("hidden");
            toggleBtn.classList.toggle("active");
            
            // Redraw overlays based on new toggle state
            this.drawOverlays();
        });
    },

    resetAnalysisPanels() {
        this.activeObjects = [];
        const canvas = document.getElementById("analysis-canvas");
        if (canvas) {
            const ctx = canvas.getContext('2d');
            ctx.clearRect(0, 0, canvas.width, canvas.height);
        }
        
        document.getElementById("analysis-caption-short").textContent = "Synthesizing...";
        document.getElementById("analysis-caption-detailed").textContent = "Synthesizing...";
        document.getElementById("analysis-explanation-body").innerHTML = '<p class="skeleton-line long"></p><p class="skeleton-line medium"></p>';
        document.getElementById("analysis-ocr-body").textContent = "Reading characters...";
        document.getElementById("analysis-objects-grid").innerHTML = "";
        
        // Reset chat history to initial state
        const chatLog = document.getElementById("chat-history-log");
        chatLog.innerHTML = `
            <div class="chat-message assistant">
                <div class="chat-msg-avatar"><i class="fa-solid fa-wand-magic-sparkles"></i></div>
                <div class="chat-msg-bubble">
                    Hello! I have fully processed your image and analyzed its contents, text, and objects. You can ask me any custom questions about this scene now. What would you like to know?
                </div>
            </div>
        `;
    }
};

// String capitalization helper
String.prototype.capitalize = function() {
    return this.charAt(0).toUpperCase() + this.slice(1);
};
