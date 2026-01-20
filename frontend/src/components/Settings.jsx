import { useState, useEffect } from 'react';
import './Settings.css';

// Popular models for quick add
const POPULAR_MODELS = [
    'openai/gpt-5.1',
    'openai/gpt-4.5-turbo',
    'google/gemini-3-pro-preview',
    'google/gemini-2.5-flash',
    'anthropic/claude-sonnet-4.5',
    'anthropic/claude-4-opus',
    'x-ai/grok-4',
    'meta-llama/llama-4-maverick',
    'deepseek/deepseek-r2',
];

function Settings({ isOpen, onClose, api }) {
    const [councilModels, setCouncilModels] = useState([]);
    const [chairmanModel, setChairmanModel] = useState('');
    const [newModel, setNewModel] = useState('');
    const [isLoading, setIsLoading] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const [error, setError] = useState('');

    // Load settings when opened
    useEffect(() => {
        if (isOpen) {
            loadSettings();
        }
    }, [isOpen]);

    const loadSettings = async () => {
        setIsLoading(true);
        setError('');
        try {
            const settings = await api.getSettings();
            setCouncilModels(settings.council_models || []);
            setChairmanModel(settings.chairman_model || '');
        } catch (err) {
            setError('Failed to load settings');
            console.error('Failed to load settings:', err);
        } finally {
            setIsLoading(false);
        }
    };

    const handleSave = async () => {
        if (councilModels.length === 0) {
            setError('At least one council model is required');
            return;
        }
        if (!chairmanModel) {
            setError('Chairman model is required');
            return;
        }

        setIsSaving(true);
        setError('');
        try {
            await api.saveSettings(councilModels, chairmanModel);
            onClose();
        } catch (err) {
            setError('Failed to save settings');
            console.error('Failed to save settings:', err);
        } finally {
            setIsSaving(false);
        }
    };

    const handleAddModel = () => {
        const model = newModel.trim();
        if (model && !councilModels.includes(model)) {
            setCouncilModels([...councilModels, model]);
            setNewModel('');
        }
    };

    const handleRemoveModel = (index) => {
        const newModels = councilModels.filter((_, i) => i !== index);
        setCouncilModels(newModels);
    };

    const handleQuickAdd = (model) => {
        if (!councilModels.includes(model)) {
            setCouncilModels([...councilModels, model]);
        }
    };

    const handleKeyPress = (e) => {
        if (e.key === 'Enter') {
            handleAddModel();
        }
    };

    if (!isOpen) return null;

    return (
        <div className="settings-overlay" onClick={onClose}>
            <div className="settings-modal" onClick={(e) => e.stopPropagation()}>
                <div className="settings-header">
                    <h2>⚙️ Council Settings</h2>
                    <button className="settings-close" onClick={onClose}>✕</button>
                </div>

                {isLoading ? (
                    <div className="settings-loading">Loading settings...</div>
                ) : (
                    <div className="settings-content">
                        {error && <div className="settings-error">{error}</div>}

                        <section className="settings-section">
                            <h3>📋 Council Members</h3>
                            <p className="settings-description">
                                Models that participate in discussions and provide individual responses.
                            </p>
                            <div className="model-list">
                                {councilModels.map((model, index) => (
                                    <div key={index} className="model-item">
                                        <span className="model-name">{model}</span>
                                        <button
                                            className="model-remove"
                                            onClick={() => handleRemoveModel(index)}
                                            title="Remove model"
                                        >
                                            🗑️
                                        </button>
                                    </div>
                                ))}
                                {councilModels.length === 0 && (
                                    <div className="model-empty">No models added yet</div>
                                )}
                            </div>

                            <div className="model-add">
                                <input
                                    type="text"
                                    value={newModel}
                                    onChange={(e) => setNewModel(e.target.value)}
                                    onKeyPress={handleKeyPress}
                                    placeholder="e.g., openai/gpt-5.1"
                                    className="model-input"
                                />
                                <button className="model-add-btn" onClick={handleAddModel}>
                                    ➕ Add
                                </button>
                            </div>

                            <div className="quick-add">
                                <span className="quick-add-label">Quick add:</span>
                                <div className="quick-add-models">
                                    {POPULAR_MODELS.filter(m => !councilModels.includes(m)).slice(0, 5).map((model) => (
                                        <button
                                            key={model}
                                            className="quick-add-btn"
                                            onClick={() => handleQuickAdd(model)}
                                        >
                                            {model.split('/')[1]}
                                        </button>
                                    ))}
                                </div>
                            </div>
                        </section>

                        <section className="settings-section">
                            <h3>👑 Chairman Model</h3>
                            <p className="settings-description">
                                The model that synthesizes the final response from all council inputs.
                            </p>
                            <select
                                value={chairmanModel}
                                onChange={(e) => setChairmanModel(e.target.value)}
                                className="chairman-select"
                            >
                                <option value="">Select a model...</option>
                                {councilModels.map((model) => (
                                    <option key={model} value={model}>
                                        {model}
                                    </option>
                                ))}
                                {!councilModels.includes(chairmanModel) && chairmanModel && (
                                    <option value={chairmanModel}>{chairmanModel}</option>
                                )}
                            </select>
                            <div className="chairman-hint">
                                Tip: Choose a model that's good at summarization and synthesis.
                            </div>
                        </section>

                        <div className="settings-actions">
                            <button className="settings-cancel" onClick={onClose}>
                                Cancel
                            </button>
                            <button
                                className="settings-save"
                                onClick={handleSave}
                                disabled={isSaving}
                            >
                                {isSaving ? 'Saving...' : '✓ Save Settings'}
                            </button>
                        </div>
                    </div>
                )}
            </div>
        </div>
    );
}

export default Settings;
