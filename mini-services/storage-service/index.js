const express = require('express');
const cors = require('cors');
const multer = require('multer');
const AWS = require('aws-sdk');
const { Storage } = require('@google-cloud/storage');
const { BlobServiceClient } = require('@azure/storage-blob');
const { v4: uuidv4 } = require('uuid');
const path = require('path');
const fs = require('fs');
const sharp = require('sharp');
const ffmpeg = require('fluent-ffmpeg');
const ffmpegStatic = require('ffmpeg-static');
const mime = require('mime-types');
const redis = require('redis');
require('dotenv').config();

// Set ffmpeg path
ffmpeg.setFfmpegPath(ffmpegStatic);

const app = express();
const PORT = process.env.PORT || 3004;

// Middleware
app.use(cors());
app.use(express.json());

// Redis client for caching
const redisClient = redis.createClient({
    url: process.env.REDIS_URL || 'redis://localhost:6379/2'
});

redisClient.on('error', (err) => console.error('Redis Client Error:', err));
redisClient.connect();

// Storage providers
const STORAGE_PROVIDERS = {
    AWS_S3: 'aws_s3',
    GOOGLE_CLOUD: 'google_cloud',
    AZURE_BLOB: 'azure_blob',
    LOCAL: 'local'
};

// Initialize storage providers
let s3Client, gcsClient, azureClient;

// AWS S3 configuration
if (process.env.AWS_ACCESS_KEY_ID && process.env.AWS_SECRET_ACCESS_KEY) {
    s3Client = new AWS.S3({
        accessKeyId: process.env.AWS_ACCESS_KEY_ID,
        secretAccessKey: process.env.AWS_SECRET_ACCESS_KEY,
        region: process.env.AWS_REGION || 'us-east-1'
    });
}

// Google Cloud Storage configuration
if (process.env.GOOGLE_CLOUD_KEY_FILE) {
    gcsClient = new Storage({
        keyFilename: process.env.GOOGLE_CLOUD_KEY_FILE,
        projectId: process.env.GOOGLE_CLOUD_PROJECT_ID
    });
}

// Azure Blob Storage configuration
if (process.env.AZURE_STORAGE_CONNECTION_STRING) {
    azureClient = BlobServiceClient.fromConnectionString(process.env.AZURE_STORAGE_CONNECTION_STRING);
}

// Local storage configuration
const LOCAL_STORAGE_PATH = process.env.LOCAL_STORAGE_PATH || './uploads';
if (!fs.existsSync(LOCAL_STORAGE_PATH)) {
    fs.mkdirSync(LOCAL_STORAGE_PATH, { recursive: true });
}

// Multer configuration for file uploads
const storage = multer.memoryStorage();
const upload = multer({
    storage,
    limits: {
        fileSize: 100 * 1024 * 1024 // 100MB limit
    },
    fileFilter: (req, file, cb) => {
        // Allow all file types for now, but you can restrict here
        cb(null, true);
    }
});

// Helper functions
function getStorageProvider() {
    return process.env.STORAGE_PROVIDER || STORAGE_PROVIDERS.LOCAL;
}

function generateFileName(originalName, prefix = '') {
    const ext = path.extname(originalName);
    const timestamp = Date.now();
    const uuid = uuidv4().split('-')[0];
    return `${prefix}${timestamp}_${uuid}${ext}`;
}

async function uploadToAWS(buffer, fileName, contentType, bucket = process.env.AWS_S3_BUCKET) {
    if (!s3Client) {
        throw new Error('AWS S3 not configured');
    }

    const params = {
        Bucket: bucket,
        Key: fileName,
        Body: buffer,
        ContentType: contentType,
        ACL: 'public-read'
    };

    const result = await s3Client.upload(params).promise();
    return result.Location;
}

async function uploadToGoogleCloud(buffer, fileName, contentType, bucket = process.env.GOOGLE_CLOUD_BUCKET) {
    if (!gcsClient) {
        throw new Error('Google Cloud Storage not configured');
    }

    const file = gcsClient.bucket(bucket).file(fileName);
    await file.save(buffer, {
        metadata: {
            contentType: contentType
        }
    });

    await file.makePublic();
    return `https://storage.googleapis.com/${bucket}/${fileName}`;
}

async function uploadToAzure(buffer, fileName, contentType, container = process.env.AZURE_CONTAINER) {
    if (!azureClient) {
        throw new Error('Azure Blob Storage not configured');
    }

    const containerClient = azureClient.getContainerClient(container);
    const blockBlobClient = containerClient.getBlockBlobClient(fileName);

    await blockBlobClient.upload(buffer, buffer.length, {
        blobHTTPHeaders: {
            blobContentType: contentType
        }
    });

    return blockBlobClient.url;
}

async function uploadToLocal(buffer, fileName) {
    const filePath = path.join(LOCAL_STORAGE_PATH, fileName);
    fs.writeFileSync(filePath, buffer);
    return `/files/${fileName}`;
}

async function uploadFile(buffer, fileName, contentType) {
    const provider = getStorageProvider();
    
    switch (provider) {
        case STORAGE_PROVIDERS.AWS_S3:
            return await uploadToAWS(buffer, fileName, contentType);
        case STORAGE_PROVIDERS.GOOGLE_CLOUD:
            return await uploadToGoogleCloud(buffer, fileName, contentType);
        case STORAGE_PROVIDERS.AZURE_BLOB:
            return await uploadToAzure(buffer, fileName, contentType);
        case STORAGE_PROVIDERS.LOCAL:
            return await uploadToLocal(buffer, fileName);
        default:
            throw new Error(`Unknown storage provider: ${provider}`);
    }
}

async function processImage(buffer, options = {}) {
    const {
        width,
        height,
        quality = 80,
        format = 'jpeg'
    } = options;

    let sharpInstance = sharp(buffer);
    
    if (width || height) {
        sharpInstance = sharpInstance.resize(width, height, {
            fit: 'inside',
            withoutEnlargement: true
        });
    }

    const processedBuffer = await sharpInstance
        .jpeg({ quality })
        .toBuffer();

    return processedBuffer;
}

async function processVideo(inputPath, outputPath, options = {}) {
    return new Promise((resolve, reject) => {
        const {
            width = 1280,
            height = 720,
            quality = 'medium'
        } = options;

        let command = ffmpeg(inputPath);

        if (width && height) {
            command = command.size(`${width}x${height}`);
        }

        command
            .videoCodec('libx264')
            .audioCodec('aac')
            .format('mp4')
            .outputOptions([
                '-movflags +faststart',
                '-preset fast',
                '-crf 23'
            ])
            .output(outputPath)
            .on('end', () => {
                resolve(outputPath);
            })
            .on('error', (err) => {
                reject(err);
            })
            .run();
    });
}

// Routes

// Health check
app.get('/health', (req, res) => {
    res.json({
        status: 'healthy',
        provider: getStorageProvider(),
        timestamp: new Date().toISOString(),
        services: {
            aws_s3: !!s3Client,
            google_cloud: !!gcsClient,
            azure_blob: !!azureClient,
            local: true
        }
    });
});

// Upload file
app.post('/upload', upload.single('file'), async (req, res) => {
    try {
        if (!req.file) {
            return res.status(400).json({ error: 'No file uploaded' });
        }

        const { originalname, buffer, mimetype, size } = req.file;
        const { prefix = 'general/', processImage: shouldProcessImage } = req.body;

        let processedBuffer = buffer;
        const fileName = generateFileName(originalname, prefix);

        // Process image if requested
        if (shouldProcessImage && mimetype.startsWith('image/')) {
            try {
                processedBuffer = await processImage(buffer, {
                    width: 1920,
                    height: 1080,
                    quality: 85
                });
            } catch (error) {
                console.error('Image processing error:', error);
                // Use original buffer if processing fails
            }
        }

        // Cache file metadata
        const metadata = {
            originalName: originalname,
            fileName: fileName,
            mimeType: mimetype,
            size: processedBuffer.length,
            uploadedAt: new Date().toISOString(),
            provider: getStorageProvider()
        };

        await redisClient.setEx(`file:${fileName}`, 3600, JSON.stringify(metadata));

        // Upload file
        const fileUrl = await uploadFile(processedBuffer, fileName, mimetype);

        res.json({
            success: true,
            file: {
                url: fileUrl,
                fileName: fileName,
                originalName: originalname,
                mimeType: mimetype,
                size: processedBuffer.length
            }
        });

    } catch (error) {
        console.error('Upload error:', error);
        res.status(500).json({ 
            error: 'Upload failed', 
            message: error.message 
        });
    }
});

// Upload multiple files
app.post('/upload/multiple', upload.array('files', 10), async (req, res) => {
    try {
        if (!req.files || req.files.length === 0) {
            return res.status(400).json({ error: 'No files uploaded' });
        }

        const { prefix = 'batch/' } = req.body;
        const uploadPromises = [];

        for (const file of req.files) {
            const fileName = generateFileName(file.originalname, prefix);
            
            // Cache file metadata
            const metadata = {
                originalName: file.originalname,
                fileName: fileName,
                mimeType: file.mimetype,
                size: file.buffer.length,
                uploadedAt: new Date().toISOString(),
                provider: getStorageProvider()
            };

            await redisClient.setEx(`file:${fileName}`, 3600, JSON.stringify(metadata));

            uploadPromises.push(
                uploadFile(file.buffer, fileName, file.mimetype)
                    .then(url => ({
                        url,
                        fileName,
                        originalName: file.originalname,
                        mimeType: file.mimetype,
                        size: file.buffer.length
                    }))
            );
        }

        const results = await Promise.all(uploadPromises);

        res.json({
            success: true,
            files: results,
            count: results.length
        });

    } catch (error) {
        console.error('Batch upload error:', error);
        res.status(500).json({ 
            error: 'Batch upload failed', 
            message: error.message 
        });
    }
});

// Upload video recording
app.post('/upload/recording', upload.single('video'), async (req, res) => {
    try {
        if (!req.file) {
            return res.status(400).json({ error: 'No video file uploaded' });
        }

        const { sessionId, userId } = req.body;
        const fileName = generateFileName(req.file.originalname, `recordings/session_${sessionId}/`);

        // Save temporary file for processing
        const tempInputPath = path.join(LOCAL_STORAGE_PATH, `temp_${fileName}`);
        const tempOutputPath = path.join(LOCAL_STORAGE_PATH, `processed_${fileName}`);

        fs.writeFileSync(tempInputPath, req.file.buffer);

        try {
            // Process video (compress, optimize)
            await processVideo(tempInputPath, tempOutputPath, {
                width: 1280,
                height: 720
            });

            const processedBuffer = fs.readFileSync(tempOutputPath);
            const fileUrl = await uploadFile(processedBuffer, fileName, 'video/mp4');

            // Cache recording metadata
            const metadata = {
                sessionId,
                userId,
                fileName,
                originalName: req.file.originalname,
                duration: req.body.duration,
                size: processedBuffer.length,
                uploadedAt: new Date().toISOString(),
                provider: getStorageProvider()
            };

            await redisClient.setEx(`recording:${sessionId}`, 7200, JSON.stringify(metadata));

            // Clean up temp files
            fs.unlinkSync(tempInputPath);
            fs.unlinkSync(tempOutputPath);

            res.json({
                success: true,
                recording: {
                    url: fileUrl,
                    fileName,
                    sessionId,
                    size: processedBuffer.length
                }
            });

        } catch (processingError) {
            console.error('Video processing error:', processingError);
            
            // Upload original if processing fails
            const fileUrl = await uploadFile(req.file.buffer, fileName, req.file.mimetype);
            
            res.json({
                success: true,
                recording: {
                    url: fileUrl,
                    fileName,
                    sessionId,
                    size: req.file.buffer.length,
                    processed: false
                }
            });
        }

    } catch (error) {
        console.error('Recording upload error:', error);
        res.status(500).json({ 
            error: 'Recording upload failed', 
            message: error.message 
        });
    }
});

// Get file metadata
app.get('/file/:fileName', async (req, res) => {
    try {
        const { fileName } = req.params;
        const metadata = await redisClient.get(`file:${fileName}`);
        
        if (!metadata) {
            return res.status(404).json({ error: 'File metadata not found' });
        }

        res.json({
            success: true,
            metadata: JSON.parse(metadata)
        });

    } catch (error) {
        console.error('Get metadata error:', error);
        res.status(500).json({ 
            error: 'Failed to get file metadata', 
            message: error.message 
        });
    }
});

// Delete file
app.delete('/file/:fileName', async (req, res) => {
    try {
        const { fileName } = req.params;
        const provider = getStorageProvider();

        // Delete from storage provider
        switch (provider) {
            case STORAGE_PROVIDERS.AWS_S3:
                await s3Client.deleteObject({
                    Bucket: process.env.AWS_S3_BUCKET,
                    Key: fileName
                }).promise();
                break;
            case STORAGE_PROVIDERS.GOOGLE_CLOUD:
                await gcsClient.bucket(process.env.GOOGLE_CLOUD_BUCKET).file(fileName).delete();
                break;
            case STORAGE_PROVIDERS.AZURE_BLOB:
                await azureClient.getContainerClient(process.env.AZURE_CONTAINER)
                    .getBlockBlobClient(fileName).delete();
                break;
            case STORAGE_PROVIDERS.LOCAL:
                const filePath = path.join(LOCAL_STORAGE_PATH, fileName);
                if (fs.existsSync(filePath)) {
                    fs.unlinkSync(filePath);
                }
                break;
        }

        // Remove from cache
        await redisClient.del(`file:${fileName}`);

        res.json({
            success: true,
            message: 'File deleted successfully'
        });

    } catch (error) {
        console.error('Delete error:', error);
        res.status(500).json({ 
            error: 'Failed to delete file', 
            message: error.message 
        });
    }
});

// Serve local files
app.get('/files/:fileName', (req, res) => {
    if (getStorageProvider() !== STORAGE_PROVIDERS.LOCAL) {
        return res.status(404).json({ error: 'Not using local storage' });
    }

    const fileName = req.params.fileName;
    const filePath = path.join(LOCAL_STORAGE_PATH, fileName);

    if (!fs.existsSync(filePath)) {
        return res.status(404).json({ error: 'File not found' });
    }

    const mimeType = mime.lookup(filePath) || 'application/octet-stream';
    res.setHeader('Content-Type', mimeType);
    res.sendFile(filePath);
});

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
    console.log(`Storage service running on port ${PORT}`);
    console.log(`Storage provider: ${getStorageProvider()}`);
    console.log(`Local storage path: ${LOCAL_STORAGE_PATH}`);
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