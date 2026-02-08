# Folder Sync Service

A Windows service that automatically syncs folders between drives with backup functionality.

## Features

- **Real-time Sync**: Monitors file system changes and syncs immediately
- **Dual Running Modes**: 
  - Service Mode: Runs as Windows background service
  - CLI Mode: Runs in foreground, stops when CLI closes
- **Backup Mechanism**: Creates zipped backups at configurable intervals
- **Backup Rotation**: Keeps only the most recent backups (user-defined limit)
- **Configurable**: Source/destination paths, backup settings, compression level
- **Comprehensive Logging**: Rotating log files with detailed information

## Installation

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Settings

You can either:

- **Use the config command**:
  ```bash
  python sync_service.py config --source C:\\SourceFolder --dest D:\\DestFolder --backup-location D:\\Backups
  ```

- **Create config.ini manually**:
  ```ini
  [sync]
  source = C:\SourceFolder
  dest = D:\DestFolder
  direction = one-way

  [backup]
  location = D:\Backups
  max_backups = 5
  interval = 60
  compression = 5

  [service]
  name = SyncService

  [logging]
  level = INFO
  file = sync_service.log
  ```

### 3. Install as Windows Service

```bash
python sync_service.py install
```

### 4. Start the Service

```bash
python sync_service.py start
```

## Usage

### Run in CLI Mode

```bash
python sync_service.py run
```

### Uninstall Service

```bash
python sync_service.py uninstall
```

### Configure Settings

```bash
# Update source and destination
python sync_service.py config --source C:\\NewSource --dest D:\\NewDest

# Update backup settings
python sync_service.py config --backup-location E:\\Backups --max-backups 10 --backup-interval 30

# Update compression level
python sync_service.py config --compression 9
```

## Configuration Options

### Sync Section
- `source`: Source directory path
- `dest`: Destination directory path
- `direction`: Sync direction (one-way/two-way)

### Backup Section
- `location`: Backup storage location
- `max_backups`: Maximum number of backups to keep
- `interval`: Backup interval in minutes
- `compression`: Compression level (1-9, 1=fastest, 9=smallest)

### Service Section
- `name`: Windows service name

### Logging Section
- `level`: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
- `file`: Log file path

## Backup Naming

Backups are stored as zip files with timestamp names:
```
sync_backup_20240101_120000.zip
```

## Logs

Logs are stored in the configured log file with rotation. Each log entry includes timestamp, level, and message.

## Troubleshooting

- **Service won't start**: Check the log file for errors
- **Sync not working**: Verify source and destination paths in config
- **Backup failures**: Check backup location permissions and disk space
- **High CPU usage**: Adjust sync frequency or exclude large files/folders

## Notes

- The service requires administrative privileges to install
- Backup rotation only occurs when creating new backups
- Large folders may take time to sync initially
- Network drives are supported but may have performance limitations
