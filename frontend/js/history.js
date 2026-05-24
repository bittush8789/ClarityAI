/**
 * ClarityAI - Paginated History Dashboard Controller
 */

const HistoryView = {
    currentPage: 1,
    limitPerPage: 6,
    totalPages: 1,

    init() {
        this.setupPaginationEvents();
        this.setupRefreshEvent();
    },

    /**
     * Loads history items from the API and renders them in the grid.
     */
    async loadHistory() {
        const grid = document.getElementById("history-grid");
        
        // 1. Show skeleton cards during fetch
        grid.innerHTML = this.renderSkeletons(3);
        
        try {
            const data = await ClarityAPI.getHistory(this.currentPage, this.limitPerPage);
            this.totalPages = data.pages || 1;
            
            this.renderHistoryGrid(data.items);
            this.updatePaginationUI();
        } catch (err) {
            grid.innerHTML = `
                <div class="history-empty-state">
                    <i class="fa-solid fa-circle-exclamation text-danger"></i>
                    <span>Failed to load history items: ${err.message}</span>
                </div>
            `;
        }
    },

    renderHistoryGrid(items) {
        const grid = document.getElementById("history-grid");
        grid.innerHTML = "";
        
        if (!items || items.length === 0) {
            grid.innerHTML = `
                <div class="history-empty-state">
                    <i class="fa-solid fa-folder-open"></i>
                    <span>No historical analyses found. Start by uploading an image!</span>
                </div>
            `;
            return;
        }
        
        items.forEach(item => {
            const card = document.createElement("div");
            card.className = "history-card";
            
            // Format timestamp nicely
            const dateStr = item.uploaded_at ? new Date(item.uploaded_at).toLocaleDateString(undefined, {
                year: 'numeric', month: 'short', day: 'numeric',
                hour: '2-digit', minute: '2-digit'
            }) : "Recent Upload";
            
            // Try to fetch thumbnail, falling back to icon if missing
            const imageUrl = item.image_url ? `${window.location.origin}${item.image_url}` : `${window.location.origin}/uploads/${item.image_id}.jpg`;
            
            card.innerHTML = `
                <div class="history-img-wrapper">
                    <img src="${imageUrl}" alt="${item.filename}" id="history-thumb-${item.image_id}">
                </div>
                <div class="history-body">
                    <div>
                        <div class="history-card-title">${item.filename}</div>
                        <div class="history-card-caption">${item.short_caption}</div>
                    </div>
                    <div class="history-card-footer">
                        <span><i class="fa-solid fa-calendar-day"></i> ${dateStr}</span>
                        <span class="gradient-text"><i class="fa-solid fa-bolt"></i> Complete</span>
                    </div>
                </div>
            `;
            
            // Error handler for broken thumbnails
            const thumbImg = card.querySelector(`#history-thumb-${item.image_id}`);
            thumbImg.onerror = () => {
                // If it fails to load, replace wrapper with generic icon
                const parent = thumbImg.parentElement;
                parent.innerHTML = `
                    <div class="image-placeholder-art" style="height: 100%; display: flex; align-items: center; justify-content: center; background-color: var(--color-bg-sidebar);">
                        <i class="fa-solid fa-image" style="font-size: 2.2rem; color: var(--color-text-muted);"></i>
                    </div>
                `;
            };
            
            // Click card triggers re-analysis loading page instantly!
            card.addEventListener("click", () => {
                // Prepopulate preview with whatever was inside thumbnail if any
                const tempPreview = document.getElementById("preview-img");
                const currentThumb = card.querySelector("img");
                if (currentThumb) {
                    tempPreview.src = currentThumb.src;
                }
                
                AnalysisView.startAnalysis(item.image_id);
            });
            
            grid.appendChild(card);
        });
    },

    updatePaginationUI() {
        const prevBtn = document.getElementById("btn-page-prev");
        const nextBtn = document.getElementById("btn-page-next");
        const infoText = document.getElementById("pagination-info-text");
        
        infoText.textContent = `Page ${this.currentPage} of ${this.totalPages}`;
        
        prevBtn.disabled = this.currentPage === 1;
        nextBtn.disabled = this.currentPage >= this.totalPages;
    },

    setupPaginationEvents() {
        const prevBtn = document.getElementById("btn-page-prev");
        const nextBtn = document.getElementById("btn-page-next");
        
        prevBtn.addEventListener("click", () => {
            if (this.currentPage > 1) {
                this.currentPage--;
                this.loadHistory();
            }
        });
        
        nextBtn.addEventListener("click", () => {
            if (this.currentPage < this.totalPages) {
                this.currentPage++;
                this.loadHistory();
            }
        });
    },

    setupRefreshEvent() {
        document.getElementById("btn-refresh-history").addEventListener("click", () => {
            this.currentPage = 1;
            this.loadHistory();
        });
    },

    renderSkeletons(count) {
        let html = "";
        for (let i = 0; i < count; i++) {
            html += `
                <div class="history-card" style="pointer-events: none;">
                    <div class="history-img-wrapper" style="background-color: var(--color-bg-app); overflow: hidden; position: relative;">
                        <div class="skeleton-line" style="height: 100%; width: 100%; border-radius: 0; margin-bottom: 0;"></div>
                    </div>
                    <div class="history-body" style="padding: 16px;">
                        <div class="skeleton-line title" style="width: 60%;"></div>
                        <div class="skeleton-line long"></div>
                        <div class="skeleton-line medium" style="margin-bottom: 0;"></div>
                    </div>
                </div>
            `;
        }
        return html;
    }
};
