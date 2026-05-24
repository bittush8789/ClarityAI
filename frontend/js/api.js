/**
 * ClarityAI Client API Interface Wrapper
 */
const API_BASE = window.location.origin; // Dynamically binds to host port (e.g. http://localhost:8000)

const ClarityAPI = {
    /**
     * Uploads an image to the backend cognitive pipeline.
     * @param {File} file - Image file object.
     * @returns {Promise<Object>} - Pending analysis model status.
     */
    async uploadImage(file) {
        const formData = new FormData();
        formData.append("file", file);
        
        const response = await fetch(`${API_BASE}/api/upload-image`, {
            method: "POST",
            body: formData
            // If JWT auth is configured, pass headers: { "Authorization": `Bearer ${token}` }
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to upload image file.");
        }
        
        return await response.json();
    },

    /**
     * Retrieves the status and extracted results of an image analysis.
     * @param {string} imageId - UUID string.
     * @returns {Promise<Object>} - Completed analysis details.
     */
    async getAnalysisStatus(imageId) {
        const response = await fetch(`${API_BASE}/api/analysis/${imageId}`);
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to retrieve analysis status.");
        }
        
        return await response.json();
    },

    /**
     * Sends a chat message query concerning an image context.
     * @param {string} imageId - UUID string.
     * @param {string} message - User query text.
     * @returns {Promise<Object>} - AI text response.
     */
    async chatWithImage(imageId, message) {
        const response = await fetch(`${API_BASE}/api/chat-with-image`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ image_id: imageId, message: message })
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to transmit chat query.");
        }
        
        return await response.json();
    },

    /**
     * Retrieves historical completed analyses from the database.
     * @param {number} page - Page index (1-based).
     * @param {number} limit - Items per page.
     * @returns {Promise<Object>} - Paginated list items.
     */
    async getHistory(page = 1, limit = 10) {
        const response = await fetch(`${API_BASE}/api/history?page=${page}&limit=${limit}`);
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to load history items.");
        }
        
        return await response.json();
    }
};
