const express = require('express');
const cors = require('cors');
const axios = require('axios');
const { translate } = require('google-translate-api-x');
const * as deepl = require('deepl-node');
const redis = require('redis');
const { v4: uuidv4 } = require('uuid');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3001;

// Middleware
app.use(cors());
app.use(express.json());

// Redis client for caching
const redisClient = redis.createClient({
    url: process.env.REDIS_URL || 'redis://localhost:6379/1'
});

redisClient.on('error', (err) => console.error('Redis Client Error:', err));
redisClient.connect();

// DeepL translator
const deeplTranslator = new deepl.Translator(process.env.DEEPL_API_KEY);

// Supported languages
const SUPPORTED_LANGUAGES = {
    'en': { name: 'English', code: 'en', deeplCode: 'en-US' },
    'es': { name: 'Spanish', code: 'es', deeplCode: 'es' },
    'fr': { name: 'French', code: 'fr', deeplCode: 'fr' },
    'de': { name: 'German', code: 'de', deeplCode: 'de' },
    'it': { name: 'Italian', code: 'it', deeplCode: 'it' },
    'pt': { name: 'Portuguese', code: 'pt', deeplCode: 'pt-PT' },
    'ru': { name: 'Russian', code: 'ru', deeplCode: 'ru' },
    'ja': { name: 'Japanese', code: 'ja', deeplCode: 'ja' },
    'ko': { name: 'Korean', code: 'ko', deeplCode: 'ko' },
    'zh': { name: 'Chinese', code: 'zh', deeplCode: 'zh-Hans' },
    'ar': { name: 'Arabic', code: 'ar', deeplCode: 'ar' },
    'hi': { name: 'Hindi', code: 'hi', deeplCode: 'hi' },
    'nl': { name: 'Dutch', code: 'nl', deeplCode: 'nl' },
    'pl': { name: 'Polish', code: 'pl', deeplCode: 'pl' },
    'tr': { name: 'Turkish', code: 'tr', deeplCode: 'tr' },
    'sv': { name: 'Swedish', code: 'sv', deeplCode: 'sv' },
    'da': { name: 'Danish', code: 'da', deeplCode: 'da' },
    'fi': { name: 'Finnish', code: 'fi', deeplCode: 'fi' },
    'no': { name: 'Norwegian', code: 'no', deeplCode: 'nb' },
    'cs': { name: 'Czech', code: 'cs', deeplCode: 'cs' },
    'hu': { name: 'Hungarian', code: 'hu', deeplCode: 'hu' },
    'ro': { name: 'Romanian', code: 'ro', deeplCode: 'ro' },
    'uk': { name: 'Ukrainian', code: 'uk', deeplCode: 'uk' },
    'th': { name: 'Thai', code: 'th', deeplCode: 'th' },
    'vi': { name: 'Vietnamese', code: 'vi', deeplCode: 'vi' },
    'id': { name: 'Indonesian', code: 'id', deeplCode: 'id' },
    'ms': { name: 'Malay', code: 'ms', deeplCode: 'ms' },
    'tl': { name: 'Filipino', code: 'tl', deeplCode: 'tl' }
};

// Translation providers
const TRANSLATION_PROVIDERS = {
    DEEPL: 'deepl',
    GOOGLE: 'google',
    AZURE: 'azure'
};

// Cache translation results
async function getCachedTranslation(text, fromLang, toLang, provider) {
    const cacheKey = `translation:${provider}:${fromLang}:${toLang}:${Buffer.from(text).toString('base64')}`;
    try {
        const cached = await redisClient.get(cacheKey);
        return cached ? JSON.parse(cached) : null;
    } catch (error) {
        console.error('Cache get error:', error);
        return null;
    }
}

async function setCachedTranslation(text, fromLang, toLang, provider, result) {
    const cacheKey = `translation:${provider}:${fromLang}:${toLang}:${Buffer.from(text).toString('base64')}`;
    try {
        await redisClient.setEx(cacheKey, 3600, JSON.stringify(result)); // Cache for 1 hour
    } catch (error) {
        console.error('Cache set error:', error);
    }
}

// DeepL translation
async function translateWithDeepL(text, fromLang, toLang) {
    try {
        const sourceLang = fromLang === 'auto' ? null : SUPPORTED_LANGUAGES[fromLang]?.deeplCode;
        const targetLang = SUPPORTED_LANGUAGES[toLang]?.deeplCode;
        
        if (!targetLang) {
            throw new Error(`Target language ${toLang} not supported by DeepL`);
        }

        const result = await deeplTranslator.translateText(text, sourceLang, targetLang);
        
        return {
            text: result.text,
            sourceLanguage: result.detectedSourceLang?.toLowerCase() || fromLang,
            targetLanguage: toLang,
            provider: TRANSLATION_PROVIDERS.DEEPL,
            confidence: 0.95, // DeepL generally has high quality
            usage: {
                characterCount: result.text?.length || 0,
                characterLimit: 500000 // DeepL free tier limit
            }
        };
    } catch (error) {
        console.error('DeepL translation error:', error);
        throw new Error(`DeepL translation failed: ${error.message}`);
    }
}

// Google Translate translation
async function translateWithGoogle(text, fromLang, toLang) {
    try {
        const result = await translate(text, { 
            from: fromLang, 
            to: toLang,
            forceBatch: false
        });

        return {
            text: result.text,
            sourceLanguage: result.from.language.iso,
            targetLanguage: toLang,
            provider: TRANSLATION_PROVIDERS.GOOGLE,
            confidence: result.raw[0]?.[2] || 0.8,
            usage: {
                characterCount: text.length,
                characterLimit: 5000 // Google Translate API limit
            }
        };
    } catch (error) {
        console.error('Google translation error:', error);
        throw new Error(`Google translation failed: ${error.message}`);
    }
}

// Main translation function
async function translateText(text, fromLang, toLang, preferredProvider = TRANSLATION_PROVIDERS.DEEPL) {
    // Check cache first
    const cached = await getCachedTranslation(text, fromLang, toLang, preferredProvider);
    if (cached) {
        return cached;
    }

    let result;
    let provider = preferredProvider;

    try {
        // Try preferred provider first
        switch (provider) {
            case TRANSLATION_PROVIDERS.DEEPL:
                result = await translateWithDeepL(text, fromLang, toLang);
                break;
            case TRANSLATION_PROVIDERS.GOOGLE:
                result = await translateWithGoogle(text, fromLang, toLang);
                break;
            default:
                throw new Error(`Unknown provider: ${provider}`);
        }
    } catch (error) {
        console.warn(`${provider} translation failed, trying fallback:`, error.message);
        
        // Fallback to Google if DeepL fails
        if (provider === TRANSLATION_PROVIDERS.DEEPL) {
            try {
                result = await translateWithGoogle(text, fromLang, toLang);
                provider = TRANSLATION_PROVIDERS.GOOGLE;
            } catch (fallbackError) {
                throw new Error(`All translation providers failed: ${fallbackError.message}`);
            }
        } else {
            throw error;
        }
    }

    // Cache the result
    await setCachedTranslation(text, fromLang, toLang, provider, result);
    
    return result;
}

// Routes

// Health check
app.get('/health', (req, res) => {
    res.json({ 
        status: 'healthy', 
        timestamp: new Date().toISOString(),
        providers: Object.values(TRANSLATION_PROVIDERS)
    });
});

// Get supported languages
app.get('/languages', (req, res) => {
    res.json({
        languages: SUPPORTED_LANGUAGES,
        count: Object.keys(SUPPORTED_LANGUAGES).length
    });
});

// Translate text
app.post('/translate', async (req, res) => {
    try {
        const { text, from = 'auto', to, provider = TRANSLATION_PROVIDERS.DEEPL } = req.body;

        if (!text || !to) {
            return res.status(400).json({ 
                error: 'Missing required parameters: text and to' 
            });
        }

        if (!SUPPORTED_LANGUAGES[to]) {
            return res.status(400).json({ 
                error: `Target language '${to}' is not supported` 
            });
        }

        if (from !== 'auto' && !SUPPORTED_LANGUAGES[from]) {
            return res.status(400).json({ 
                error: `Source language '${from}' is not supported` 
            });
        }

        const result = await translateText(text, from, to, provider);
        
        res.json({
            success: true,
            ...result
        });

    } catch (error) {
        console.error('Translation error:', error);
        res.status(500).json({ 
            error: 'Translation failed', 
            message: error.message 
        });
    }
});

// Batch translation
app.post('/translate/batch', async (req, res) => {
    try {
        const { texts, from = 'auto', to, provider = TRANSLATION_PROVIDERS.DEEPL } = req.body;

        if (!Array.isArray(texts) || !to) {
            return res.status(400).json({ 
                error: 'Missing required parameters: texts (array) and to' 
            });
        }

        if (!SUPPORTED_LANGUAGES[to]) {
            return res.status(400).json({ 
                error: `Target language '${to}' is not supported` 
            });
        }

        const results = [];
        const errors = [];

        for (let i = 0; i < texts.length; i++) {
            try {
                const result = await translateText(texts[i], from, to, provider);
                results.push({ index: i, ...result });
            } catch (error) {
                errors.push({ index: i, error: error.message });
            }
        }

        res.json({
            success: true,
            results,
            errors,
            totalProcessed: texts.length,
            successCount: results.length,
            errorCount: errors.length
        });

    } catch (error) {
        console.error('Batch translation error:', error);
        res.status(500).json({ 
            error: 'Batch translation failed', 
            message: error.message 
        });
    }
});

// Detect language
app.post('/detect', async (req, res) => {
    try {
        const { text } = req.body;

        if (!text) {
            return res.status(400).json({ 
                error: 'Missing required parameter: text' 
            });
        }

        // Use Google Translate for language detection
        const result = await translate(text, { to: 'en' });
        
        res.json({
            success: true,
            detectedLanguage: result.from.language.iso,
            confidence: result.from.language.confidence || 0.8,
            provider: TRANSLATION_PROVIDERS.GOOGLE
        });

    } catch (error) {
        console.error('Language detection error:', error);
        res.status(500).json({ 
            error: 'Language detection failed', 
            message: error.message 
        });
    }
});

// Get translation usage statistics
app.get('/usage', async (req, res) => {
    try {
        const provider = req.query.provider || TRANSLATION_PROVIDERS.DEEPL;
        
        // This would typically connect to the provider's API to get usage stats
        // For now, return mock data
        const usageStats = {
            provider,
            characterCount: Math.floor(Math.random() * 100000),
            characterLimit: provider === TRANSLATION_PROVIDERS.DEEPL ? 500000 : 2000000,
            resetDate: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString()
        };

        res.json({
            success: true,
            usage: usageStats
        });

    } catch (error) {
        console.error('Usage stats error:', error);
        res.status(500).json({ 
            error: 'Failed to get usage statistics', 
            message: error.message 
        });
    }
});

// Validate translation quality
app.post('/validate', async (req, res) => {
    try {
        const { originalText, translatedText, fromLang, toLang } = req.body;

        if (!originalText || !translatedText || !fromLang || !toLang) {
            return res.status(400).json({ 
                error: 'Missing required parameters: originalText, translatedText, fromLang, toLang' 
            });
        }

        // Simple validation using back-translation
        const backTranslation = await translateText(translatedText, toLang, fromLang, TRANSLATION_PROVIDERS.GOOGLE);
        
        // Calculate similarity score (simplified)
        const similarity = calculateSimilarity(originalText, backTranslation.text);
        
        res.json({
            success: true,
            quality: {
                score: similarity,
                backTranslation: backTranslation.text,
                recommendation: similarity > 0.8 ? 'good' : similarity > 0.6 ? 'acceptable' : 'poor'
            }
        });

    } catch (error) {
        console.error('Validation error:', error);
        res.status(500).json({ 
            error: 'Validation failed', 
            message: error.message 
        });
    }
});

// Simple text similarity calculation
function calculateSimilarity(text1, text2) {
    const words1 = text1.toLowerCase().split(/\s+/);
    const words2 = text2.toLowerCase().split(/\s+/);
    
    const commonWords = words1.filter(word => words2.includes(word));
    const totalWords = Math.max(words1.length, words2.length);
    
    return totalWords > 0 ? commonWords.length / totalWords : 0;
}

// Error handling middleware
app.use((error, req, res, next) => {
    console.error('Unhandled error:', error);
    res.status(500).json({
        error: 'Internal server error',
        message: process.env.NODE_ENV === 'development' ? error.message : 'Something went wrong'
    });
});

// Start server
app.listen(PORT, () => {
    console.log(`Translation API server running on port ${PORT}`);
    console.log(`Supported languages: ${Object.keys(SUPPORTED_LANGUAGES).length}`);
    console.log(`Available providers: ${Object.values(TRANSLATION_PROVIDERS).join(', ')}`);
});

// Graceful shutdown
process.on('SIGTERM', () => {
    console.log('SIGTERM received, shutting down gracefully');
    redisClient.quit(() => {
        process.exit(0);
    });
});

process.on('SIGINT', () => {
    console.log('SIGINT received, shutting down gracefully');
    redisClient.quit(() => {
        process.exit(0);
    });
});