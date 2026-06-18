import os
import subprocess
import time
import logging
import threading
import paramiko
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from typing import Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum

# Enumeration for all sync operation types
class OperationType(Enum):
    UPLOAD = "upload"
    DOWNLOAD = "download"
    DELETE_LOCAL = "delete_local"
    DELETE_REMOTE = "delete_remote"


# Global synchronization configuration dataclass
@dataclass
class Config:
    host: str = "10.254.254.1"
    port: int = 22
    username: str = "jpkuser"
    password: str = "jpkjpk"  # Hardcoded SFTP authentication password
    local_dir: str = r"F:/Users/hhd/Desktop/jpk"
    remote_dir: str = "/home/jpkuser/Desktop/hhd"
    log_file: str = r"C:\sync_logs\sftp_sync.log"
    check_interval: int = 5  # Time interval (seconds) to poll remote directory changes
    max_retries: int = 3  # Maximum retry attempts for failed SFTP file operations
    excluded_patterns: List[str] = field(default_factory=lambda: [
        '.git', 'node_modules', '*.tmp', '*.log', 'logs/'
    ])

# Dataclass to record file metadata for change comparison
@dataclass
class FileState:
    mtime: float          # File last modified timestamp
    size: int             # File byte size
    exists: bool          # Flag indicating if the file currently exists
    last_checked: float = field(default_factory=time.time)  # Last metadata refresh timestamp

# SFTP connection handler, manages connection lifecycle and file operations
class SftpConnector:
    def __init__(self, config: Config, logger: logging.Logger):
        self.config = config
        self.logger = logger
        self.ssh = None        # Paramiko SSH client instance
        self.sftp = None       # Paramiko SFTP session instance
        self.connected = False # Connection alive status flag

    def connect(self) -> bool:
        """Establish SSH + SFTP connection to remote server"""
        try:
            # Close existing connection before reconnecting
            if self.connected:
                self.disconnect()

            self.ssh = paramiko.SSHClient()
            # Automatically accept unknown remote host keys
            self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.ssh.connect(
                self.config.host,
                port=self.config.port,
                username=self.config.username,
                password=self.config.password,
                timeout=10
            )

            # Open SFTP subsystem over SSH channel
            self.sftp = self.ssh.open_sftp()
            self.connected = True
            self.logger.info("SFTP connection established successfully")
            return True
        except Exception as e:
            self.logger.error(f"SFTP connection failed: {e}")
            self.connected = False
            return False

    def disconnect(self):
        """Gracefully close SFTP and SSH connections"""
        try:
            if self.sftp:
                self.sftp.close()
            if self.ssh:
                self.ssh.close()
            self.connected = False
            self.logger.info("SFTP connection closed")
        except Exception as e:
            self.logger.error(f"Error occurred while closing connection: {e}")

    def execute_with_retry(self, func, *args, **kwargs):
        """Wrapper to execute SFTP functions with automatic retry logic"""
        retries = 0
        while retries < self.config.max_retries:
            try:
                # Reconnect if session dropped
                if not self.connected and not self.connect():
                    retries += 1
                    time.sleep(2)
                    continue
                return func(*args, **kwargs)
            except FileNotFoundError as e:
                self.logger.warning(f"Target file not found: {e}")
                self.connected = False
                return False  # File missing, no need for further retries
            except Exception as e:
                self.logger.error(f"SFTP operation failed: {e}")
                self.connected = False
                retries += 1
                time.sleep(2)
        self.logger.error(f"Operation reached maximum retry limit: {func.__name__}")
        return None

    def file_exists(self, remote_path: str) -> bool:
        """Check if a file exists on remote SFTP server"""
        def _check():
            try:
                self.sftp.stat(remote_path)
                return True
            except FileNotFoundError:
                return False
        return self.execute_with_retry(_check)

    def get_remote_file_list(self) -> Optional[Dict[str, Dict]]:
        """Fetch full metadata list of all files inside remote target directory"""
        def _list_files():
            files = {}
            try:
                for item in self.sftp.listdir_attr(self.config.remote_dir):
                    # Skip system current/parent directory entries
                    if item.filename in ['.', '..']:
                        continue
                    files[item.filename] = {
                        'size': item.st_size,
                        'mtime': item.st_mtime,
                        'is_dir': item.st_mode & 0o40000 != 0
                    }
            except Exception as e:
                self.logger.error(f"Failed to fetch remote file list: {e}")
                return None
            return files
        return self.execute_with_retry(_list_files)

    def upload_file(self, local_path: str, remote_path: str) -> bool:
        """Upload single local file to remote SFTP path"""
        def _upload():
            # Auto-create parent remote directory if missing
            remote_dir = os.path.dirname(remote_path)
            self._ensure_remote_dir_exists(remote_dir)
            # Perform file upload
            self.sftp.put(local_path, remote_path)
            return True
        return self.execute_with_retry(_upload)

    def download_file(self, remote_path: str, local_path: str) -> bool:
        """Download single remote file to local disk path"""
        def _download():
            # Skip download if remote source file missing
            if not self.file_exists(remote_path):
                self.logger.warning(f"Remote file missing, skip download: {remote_path}")
                return False
            # Create local parent directory if it does not exist
            local_dir = os.path.dirname(local_path)
            if not os.path.exists(local_dir):
                os.makedirs(local_dir)
            # Execute file download
            self.sftp.get(remote_path, local_path)
            return True
        return self.execute_with_retry(_download)

    def delete_remote_file(self, remote_path: str) -> bool:
        """Delete specified file on remote SFTP server"""
        def _delete():
            # Skip deletion if remote file already removed
            if not self.file_exists(remote_path):
                self.logger.warning(f"Remote file missing, skip deletion: {remote_path}")
                return True
            # Remove remote file
            self.sftp.remove(remote_path)
            return True
        return self.execute_with_retry(_delete)

    def _ensure_remote_dir_exists(self, remote_dir: str):
        """Recursively create remote directory tree if path does not exist"""
        try:
            self.sftp.stat(remote_dir)
        except FileNotFoundError:
            parent_dir = os.path.dirname(remote_dir)
            # Recursively build parent directories first
            if parent_dir != remote_dir:
                self._ensure_remote_dir_exists(parent_dir)
            self.sftp.mkdir(remote_dir)


# Event handler to capture local file system modification events
class LocalSyncHandler(FileSystemEventHandler):
    def __init__(self, sync_manager):
        self.sync_manager = sync_manager

    def on_any_event(self, event):
        """Entry point for all local file change events"""
        # Ignore directory events and excluded file paths
        if event.is_directory or self.sync_manager.is_excluded(event.src_path):
            return
        # Short delay to avoid reading incomplete files during write operations
        time.sleep(0.1)
        # Calculate relative path and convert to SFTP-compatible remote path
        rel_path = os.path.relpath(event.src_path, self.sync_manager.config.local_dir)
        remote_path = os.path.join(self.sync_manager.config.remote_dir, rel_path).replace('\\', '/')

        if event.event_type == 'created' or event.event_type == 'modified':
            self.sync_manager.logger.info(f"Detected local file create/modify: {rel_path}")
            self.sync_manager.perform_sync(OperationType.UPLOAD, event.src_path, remote_path)
        elif event.event_type == 'deleted':
            self.sync_manager.logger.info(f"Detected local file deletion: {rel_path}")
            self.sync_manager.perform_sync(OperationType.DELETE_REMOTE, None, remote_path)


# Core manager class to coordinate bidirectional SFTP file synchronization
class SyncManager:
    def __init__(self, config: Config):
        self.config = config
        self.logger = self._setup_logger()
        self.sftp = SftpConnector(config, self.logger)
        self.running = False  # Main service running flag
        self.observer = None  # Local file watchdog observer instance
        self.remote_watcher_thread = None  # Background thread for remote polling
        self.sync_lock = threading.Lock()  # Mutex lock to prevent concurrent sync tasks
        self.local_state: Dict[str, FileState] = {}  # Cached metadata of local directory files
        self.remote_state: Dict[str, FileState] = {}  # Cached metadata of remote directory files

    def _setup_logger(self):
        """Initialize file + console logging handler"""
        logger = logging.getLogger("sftp_sync")
        logger.setLevel(logging.INFO)

        # Avoid duplicate log handlers on repeated initialization
        if not logger.handlers:
            # Create log storage directory if missing
            log_dir = os.path.dirname(self.config.log_file)
            if not os.path.exists(log_dir):
                os.makedirs(log_dir)
            # Configure file log and console output
            file_handler = logging.FileHandler(self.config.log_file, encoding='utf-8')
            console_handler = logging.StreamHandler()
            log_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
            file_handler.setFormatter(log_formatter)
            console_handler.setFormatter(log_formatter)
            logger.addHandler(file_handler)
            logger.addHandler(console_handler)
        return logger

    def is_excluded(self, path: str) -> bool:
        """Check if given file path matches any exclude filter rule"""
        for pattern in self.config.excluded_patterns:
            # Match suffix wildcard patterns like *.tmp
            if pattern.startswith('*.') and path.endswith(pattern[1:]):
                return True
            # Match substring directory/file patterns
            if pattern in path:
                return True
        return False

    def start(self):
        """Start full synchronization service"""
        self.logger.info("Starting bidirectional SFTP sync service...")
        self.running = True
        # Complete full initial sync before starting real-time watchers
        self.initial_sync()
        # Launch local file real-time monitor
        self._start_local_watcher()
        # Launch background remote directory polling thread
        self._start_remote_watcher()
        self.logger.info("SFTP synchronization service started successfully")

    def stop(self):
        """Gracefully shut down all sync components and connections"""
        self.logger.info("Stopping SFTP synchronization service...")
        self.running = False
        # Terminate local watchdog observer
        if self.observer:
            self.observer.stop()
            self.observer.join(timeout=5)
        # Wait for remote polling thread to exit
        if self.remote_watcher_thread:
            self.remote_watcher_thread.join(timeout=5)
        # Close SFTP connection
        self.sftp.disconnect()
        self.logger.info("SFTP synchronization service fully stopped")

    def perform_sync(self, action: OperationType, local_path: Optional[str], remote_path: Optional[str]):
        """Execute single file sync operation with retry logic and thread lock"""
        self.logger.info(f"Executing sync operation: {action.value} | Target: {local_path or remote_path}")
        # Lock block to prevent overlapping sync tasks
        with self.sync_lock:
            success = False
            retries = 0
            while retries < self.config.max_retries:
                try:
                    if action == OperationType.UPLOAD:
                        # Abort upload if local source file deleted mid-operation
                        if not os.path.exists(local_path):
                            self.logger.warning(f"Local source file missing, skip upload: {local_path}")
                            return False
                        success = self.sftp.upload_file(local_path, remote_path)
                        # Refresh cached file metadata after successful upload
                        if success:
                            rel_path = os.path.relpath(local_path, self.config.local_dir)
                            try:
                                stat = os.stat(local_path)
                                self.local_state[rel_path] = FileState(
                                    mtime=stat.st_mtime,
                                    size=stat.st_size,
                                    exists=True,
                                    last_checked=time.time()
                                )
                                self.remote_state[rel_path] = FileState(
                                    mtime=stat.st_mtime,
                                    size=stat.st_size,
                                    exists=True,
                                    last_checked=time.time()
                                )
                            except Exception as e:
                                self.logger.warning(f"Failed to update cached file metadata: {e}")

                    elif action == OperationType.DOWNLOAD:
                        success = self.sftp.download_file(remote_path, local_path)
                        # Refresh cached file metadata after successful download
                        if success:
                            rel_path = os.path.relpath(local_path, self.config.local_dir)
                            try:
                                stat = os.stat(local_path)
                                self.local_state[rel_path] = FileState(
                                    mtime=stat.st_mtime,
                                    size=stat.st_size,
                                    exists=True,
                                    last_checked=time.time()
                                )
                                self.remote_state[rel_path] = FileState(
                                    mtime=stat.st_mtime,
                                    size=stat.st_size,
                                    exists=True,
                                    last_checked=time.time()
                                )
                            except Exception as e:
                                self.logger.warning(f"Failed to update cached file metadata: {e}")

                    elif action == OperationType.DELETE_REMOTE:
                        rel_path = os.path.basename(remote_path) if remote_path else ""
                        # Execute remote file deletion only if file exists
                        if self.sftp.file_exists(remote_path):
                            success = self.sftp.delete_remote_file(remote_path)
                            if success:
                                # Mark file as deleted in cache to avoid duplicate tasks
                                self.remote_state[rel_path] = FileState(
                                    mtime=0,
                                    size=0,
                                    exists=False,
                                    last_checked=time.time()
                                )
                        else:
                            success = True  # Deletion treated as complete if file already missing

                    elif action == OperationType.DELETE_LOCAL:
                        if os.path.exists(local_path):
                            try:
                                os.remove(local_path)
                                success = True
                                # Update local cache state
                                rel_path = os.path.relpath(local_path, self.config.local_dir)
                                self.local_state[rel_path] = FileState(
                                    mtime=0,
                                    size=0,
                                    exists=False,
                                    last_checked=time.time()
                                )
                            except PermissionError as e:
                                self.logger.warning(f"File locked, cannot delete: {local_path}, error: {e}")
                                success = False
                        else:
                            success = True  # Deletion treated as complete if file already missing

                    # Exit retry loop if operation succeeded
                    if success:
                        self.logger.info(f"Sync completed successfully: {action.value} | {local_path or remote_path}")
                        break
                    # Increment retry counter and wait before next attempt
                    else:
                        retries += 1
                        self.logger.warning(f"Sync failed, retry attempt ({retries}/{self.config.max_retries}): {action.value}")
                        time.sleep(1)
                except Exception as e:
                    retries += 1
                    self.logger.error(f"Sync runtime error, retry attempt ({retries}/{self.config.max_retries}): {e}")
                    time.sleep(1)
            # Log permanent failure after exhausting all retries
            if not success:
                self.logger.error(f"Sync permanently failed after all retries: {action.value} | {local_path or remote_path}")

    def initial_sync(self):
        """One-time full bidirectional sync executed on service startup"""
        self.logger.info("Performing initial full bidirectional synchronization...")
        local_files = self._get_local_file_list()
        remote_files = self.sftp.get_remote_file_list()

        # Abort initial sync if directory listing cannot be retrieved
        if not local_files or not remote_files:
            self.logger.warning("Initial sync aborted: unable to fetch directory file lists")
            return

        # Compare all unique filenames from both local and remote directories
        for filename in set(local_files.keys()).union(set(remote_files.keys())):
            local_info = local_files.get(filename)
            remote_info = remote_files.get(filename)

            # Case 1: File exists locally but missing remotely → upload local file
            if local_info and not remote_info:
                local_path = os.path.join(self.config.local_dir, filename)
                remote_path = os.path.join(self.config.remote_dir, filename).replace('\\', '/')
                self.perform_sync(OperationType.UPLOAD, local_path, remote_path)
            # Case 2: File exists remotely but missing locally → download remote file
            elif not local_info and remote_info:
                local_path = os.path.join(self.config.local_dir, filename)
                remote_path = os.path.join(self.config.remote_dir, filename).replace('\\', '/')
                self.perform_sync(OperationType.DOWNLOAD, local_path, remote_path)
            # Case 3: File exists on both sides, compare modification timestamps
            elif local_info and remote_info:
                if local_info['mtime'] > remote_info['mtime']:
                    # Local file is newer → upload overwrite remote copy
                    local_path = os.path.join(self.config.local_dir, filename)
                    remote_path = os.path.join(self.config.remote_dir, filename).replace('\\', '/')
                    self.perform_sync(OperationType.UPLOAD, local_path, remote_path)
                elif remote_info['mtime'] > local_info['mtime']:
                    # Remote file is newer → download overwrite local copy
                    local_path = os.path.join(self.config.local_dir, filename)
                    remote_path = os.path.join(self.config.remote_dir, filename).replace('\\', '/')
                    self.perform_sync(OperationType.DOWNLOAD, local_path, remote_path)
        # Refresh cached file metadata after full initial sync
        self._update_file_states(local_files, remote_files)

    def _update_file_states(self, local_files: Dict, remote_files: Dict):
        """Refresh local and remote cached file metadata storage"""
        current_time = time.time()
        # Update metadata for existing local files
        for filename, info in local_files.items():
            self.local_state[filename] = FileState(
                mtime=info['mtime'],
                size=info['size'],
                exists=True,
                last_checked=current_time
            )
        # Mark deleted local files in cache and clean stale records
        for filename in list(self.local_state.keys()):
            if filename not in local_files:
                if self.local_state[filename].exists:
                    self.local_state[filename] = FileState(mtime=0, size=0, exists=False, last_checked=current_time)
                else:
                    # Remove stale deleted file records older than 1 hour
                    if current_time - self.local_state[filename].last_checked > 3600:
                        del self.local_state[filename]
        # Update metadata for existing remote files
        for filename, info in remote_files.items():
            self.remote_state[filename] = FileState(
                mtime=info['mtime'],
                size=info['size'],
                exists=True,
                last_checked=current_time
            )
        # Mark deleted remote files in cache and clean stale records
        for filename in list(self.remote_state.keys()):
            if filename not in remote_files:
                if self.remote_state[filename].exists:
                    self.remote_state[filename] = FileState(mtime=0, size=0, exists=False, last_checked=current_time)
                else:
                    # Remove stale deleted file records older than 1 hour
                    if current_time - self.remote_state[filename].last_checked > 3600:
                        del self.remote_state[filename]

    def _get_local_file_list(self) -> Dict[str, Dict]:
        """Scan local target directory and return metadata dict of all valid files"""
        files = {}
        try:
            for item in os.listdir(self.config.local_dir):
                item_path = os.path.join(self.config.local_dir, item)
                # Skip excluded files and folders
                if self.is_excluded(item_path):
                    continue
                try:
                    stat = os.stat(item_path)
                    files[item] = {
                        'size': stat.st_size,
                        'mtime': stat.st_mtime,
                        'is_dir': os.path.isdir(item_path)
                    }
                except Exception as e:
                    self.logger.warning(f"Failed to read metadata for local file: {item_path}, error: {e}")
            return files
        except Exception as e:
            self.logger.error(f"Failed to scan local directory file list: {e}")
            return {}

    def _start_local_watcher(self):
        """Initialize and start real-time local file system watchdog"""
        event_handler = LocalSyncHandler(self)
        self.observer = Observer()
        # Recursively monitor all subfolders inside target local directory
        self.observer.schedule(event_handler, self.config.local_dir, recursive=True)
        self.observer.start()
        self.logger.info(f"Real-time monitor enabled for local directory: {self.config.local_dir}")

    def _start_remote_watcher(self):
        """Spawn background daemon thread to poll remote directory changes periodically"""
        self.remote_watcher_thread = threading.Thread(target=self._watch_remote_changes, daemon=True)
        self.remote_watcher_thread.start()
        self.logger.info("Background remote directory polling thread started")

    def _watch_remote_changes(self):
        """Main loop of remote polling thread, detects remote file additions/deletions"""
        while self.running:
            try:
                remote_files = self.sftp.get_remote_file_list()
                # Skip current loop iteration if remote directory cannot be read
                if not remote_files:
                    time.sleep(self.config.check_interval)
                    continue
                # Compare current remote file list against cached historical state
                for filename in set(remote_files.keys()).union(set(self.remote_state.keys())):
                    remote_info = remote_files.get(filename)
                    remote_state = self.remote_state.get(filename)
                    # Case 1: New file created on remote server
                    if remote_info and (not remote_state or not remote_state.exists):
                        self.logger.info(f"Detected new remote file: {filename}")
                        local_path = os.path.join(self.config.local_dir, filename)
                        remote_path = os.path.join(self.config.remote_dir, filename).replace('\\', '/')
                        self.perform_sync(OperationType.DOWNLOAD, local_path, remote_path)
                        # Trigger prediction script after downloading new remote file
                        subprocess.run(['python', 'predict.py'])
                    # Case 2: File deleted from remote server
                    elif not remote_info and remote_state and remote_state.exists:
                        self.logger.info(f"Detected remote file deletion: {filename}")
                        local_path = os.path.join(self.config.local_dir, filename)
                        # Delete matching local file if it still exists
                        if os.path.exists(local_path):
                            self.perform_sync(OperationType.DELETE_LOCAL, local_path, None)
                        else:
                            # Directly update cache if local file already removed
                            rel_path = os.path.relpath(local_path, self.config.local_dir)
                            self.local_state[rel_path] = FileState(mtime=0, size=0, exists=False, last_checked=time.time())
                            self.logger.info(f"Local file already deleted, update cache directly: {local_path}")
                # Refresh remote file metadata cache after each poll cycle
                self._update_file_states({}, remote_files)
            except Exception as e:
                self.logger.error(f"Error occurred during remote directory polling: {e}")
            # Sleep for configured interval before next remote poll
            time.sleep(self.config.check_interval)


# Main program entry point
def main():
    # Load default synchronization configuration
    config = Config()
    # Pre-flight validation: check if target local directory exists
    if not os.path.exists(config.local_dir):
        print(f"ERROR: Target local directory does not exist - {config.local_dir}")
        return 1
    # Initialize core sync manager instance
    sync_manager = SyncManager(config)
    try:
        sync_manager.start()
        print("Service running, press Ctrl+C to terminate...")
        # Keep main thread alive
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        # Capture Ctrl+C shutdown signal
        pass
    finally:
        # Clean shutdown of all sync components
        sync_manager.stop()
        return 0

# Program entry execution guard
if __name__ == "__main__":
    main()