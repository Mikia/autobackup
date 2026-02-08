import os
import sys
import argparse
import configparser
import logging
import logging.handlers
import shutil
import zipfile
import time
from datetime import datetime
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import schedule

class SyncEventHandler(FileSystemEventHandler):
    def __init__(self, source, dest):
        self.source = source
        self.dest = dest
    
    def on_modified(self, event):
        if not event.is_directory:
            self.sync_file(event.src_path)
    
    def on_created(self, event):
        if event.is_directory:
            self.sync_directory(event.src_path)
        else:
            self.sync_file(event.src_path)
    
    def on_deleted(self, event):
        dest_path = event.src_path.replace(self.source, self.dest)
        if os.path.exists(dest_path):
            if os.path.isdir(dest_path):
                shutil.rmtree(dest_path)
            else:
                os.remove(dest_path)
            logging.info(f"Deleted: {dest_path}")
    
    def on_moved(self, event):
        dest_src = event.src_path.replace(self.source, self.dest)
        dest_dest = event.dest_path.replace(self.source, self.dest)
        if os.path.exists(dest_src):
            if os.path.isdir(dest_src):
                os.makedirs(os.path.dirname(dest_dest), exist_ok=True)
                shutil.move(dest_src, dest_dest)
            else:
                os.makedirs(os.path.dirname(dest_dest), exist_ok=True)
                shutil.move(dest_src, dest_dest)
            logging.info(f"Moved: {dest_src} → {dest_dest}")
    
    def sync_file(self, src_path):
        dest_path = src_path.replace(self.source, self.dest)
        os.makedirs(os.path.dirname(dest_path), exist_ok=True)
        shutil.copy2(src_path, dest_path)
        logging.info(f"Synced: {src_path} → {dest_path}")
    
    def sync_directory(self, src_path):
        dest_path = src_path.replace(self.source, self.dest)
        os.makedirs(dest_path, exist_ok=True)
        logging.info(f"Synced directory: {src_path} → {dest_path}")

class SyncService:
    def __init__(self, config_file='config.ini'):
        self.config_file = config_file
        self.config = self.load_config()
        self.setup_logging()
    
    def load_config(self):
        config = configparser.ConfigParser()
        if os.path.exists(self.config_file):
            config.read(self.config_file)
        else:
            config = self.generate_default_config()
        return config
    
    def generate_default_config(self):
        config = configparser.ConfigParser()
        config['sync'] = {
            'source': 'C:\\SourceFolder',
            'dest': 'D:\\DestFolder',
            'direction': 'one-way'
        }
        config['backup'] = {
            'location': 'D:\\Backups',
            'max_backups': '5',
            'interval': '60',
            'compression': '5'
        }
        config['service'] = {
            'name': 'SyncService'
        }
        config['logging'] = {
            'level': 'INFO',
            'file': 'sync_service.log'
        }
        with open(self.config_file, 'w') as f:
            config.write(f)
        return config
    
    def setup_logging(self):
        log_level = getattr(logging, self.config['logging']['level'], logging.INFO)
        log_file = self.config['logging']['file']
        
        logger = logging.getLogger()
        logger.setLevel(log_level)
        
        # 使用 UTF-8 编码创建日志处理器
        handler = logging.handlers.RotatingFileHandler(
            log_file, maxBytes=10485760, backupCount=5, encoding='utf-8'
        )
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        handler.setFormatter(formatter)
        
        if not logger.handlers:
            logger.addHandler(handler)
    
    def sync_initial(self):
        source = self.config['sync']['source']
        dest = self.config['sync']['dest']
        
        if os.path.exists(source):
            # 确保目标目录的父目录存在
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            
            if os.path.exists(dest):
                shutil.rmtree(dest)
            shutil.copytree(source, dest)
            logging.info(f"Initial sync completed: {source} → {dest}")
            print(f"Initial sync completed: {source} → {dest}")
        else:
            error_msg = f"Source directory does not exist: {source}"
            logging.error(error_msg)
            print(f"Error: {error_msg}")
            print("Please configure a valid source directory using the 'config' command.")
    
    def create_backup(self):
        source = self.config['sync']['source']
        backup_location = self.config['backup']['location']
        max_backups = int(self.config['backup']['max_backups'])
        compression = int(self.config['backup']['compression'])
        
        # 检查源目录是否存在
        if not os.path.exists(source):
            error_msg = f"Source directory does not exist: {source}"
            logging.error(error_msg)
            print(f"Error: {error_msg}")
            return
        
        # 确保备份目录存在
        os.makedirs(backup_location, exist_ok=True)
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_name = f'sync_backup_{timestamp}.zip'
        backup_path = os.path.join(backup_location, backup_name)
        
        try:
            with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=compression) as zipf:
                for root, dirs, files in os.walk(source):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, source)
                        zipf.write(file_path, arcname)
            logging.info(f"Backup created: {backup_path}")
            print(f"Backup created: {backup_path}")
            
            self.rotate_backups(backup_location, max_backups)
        except Exception as e:
            error_msg = f"Error creating backup: {e}"
            logging.error(error_msg)
            print(f"Error: {error_msg}")
    
    def rotate_backups(self, backup_location, max_backups):
        backups = [f for f in os.listdir(backup_location) if f.startswith('sync_backup_') and f.endswith('.zip')]
        backups.sort()
        
        while len(backups) > max_backups:
            oldest_backup = backups.pop(0)
            oldest_path = os.path.join(backup_location, oldest_backup)
            try:
                os.remove(oldest_path)
                logging.info(f"Rotated backup: {oldest_path}")
            except Exception as e:
                logging.error(f"Error rotating backup: {e}")
    
    def start_sync(self):
        source = self.config['sync']['source']
        dest = self.config['sync']['dest']
        
        # 检查源目录是否存在
        if not os.path.exists(source):
            error_msg = f"Source directory does not exist: {source}"
            logging.error(error_msg)
            print(f"Error: {error_msg}")
            print("Please configure a valid source directory using the 'config' command.")
            return
        
        # 检查目标目录是否存在，不存在则创建
        if not os.path.exists(dest):
            os.makedirs(dest, exist_ok=True)
            logging.info(f"Created destination directory: {dest}")
        
        event_handler = SyncEventHandler(source, dest)
        observer = Observer()
        observer.schedule(event_handler, source, recursive=True)
        observer.start()
        
        interval = int(self.config['backup']['interval'])
        schedule.every(interval).minutes.do(self.create_backup)
        
        logging.info(f"Sync service started. Monitoring: {source}")
        print(f"Sync service started. Monitoring: {source}")
        print("Press Ctrl+C to stop the service.")
        
        try:
            while True:
                schedule.run_pending()
                time.sleep(1)
        except KeyboardInterrupt:
            observer.stop()
            observer.join()
            logging.info("Sync service stopped by user")
            print("Sync service stopped by user.")
    
    def install_service(self):
        import win32serviceutil
        import win32service
        import win32event
        import servicemanager
        
        class SyncServiceWin32(win32serviceutil.ServiceFramework):
            _svc_name_ = self.config['service']['name']
            _svc_display_name_ = 'Folder Sync Service'
            _svc_description_ = 'Automatically syncs folders between drives'
            
            def __init__(self, args):
                win32serviceutil.ServiceFramework.__init__(self, args)
                self.hWaitStop = win32event.CreateEvent(None, 0, 0, None)
                self.service = SyncService(self.config_file)
            
            def SvcStop(self):
                self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
                win32event.SetEvent(self.hWaitStop)
            
            def SvcDoRun(self):
                servicemanager.LogMsg(servicemanager.EVENTLOG_INFORMATION_TYPE,
                                      servicemanager.PYS_SERVICE_STARTED,
                                      (self._svc_name_, ''))
                self.service.sync_initial()
                self.service.start_sync()
        
        if len(sys.argv) == 1:
            servicemanager.Initialize()
            servicemanager.PrepareToHostSingle(SyncServiceWin32)
            servicemanager.StartServiceCtrlDispatcher()
        else:
            win32serviceutil.HandleCommandLine(SyncServiceWin32)
    
    def uninstall_service(self):
        import win32serviceutil
        service_name = self.config['service']['name']
        try:
            win32serviceutil.RemoveService(service_name)
            logging.info(f"Service uninstalled: {service_name}")
        except Exception as e:
            logging.error(f"Error uninstalling service: {e}")

    def run_cli(self):
        self.sync_initial()
        self.create_backup()
        self.start_sync()

def main():
    parser = argparse.ArgumentParser(description='Folder Sync Service')
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    install_parser = subparsers.add_parser('install', help='Install as Windows service')
    install_parser.add_argument('--config', default='config.ini', help='Configuration file')
    
    uninstall_parser = subparsers.add_parser('uninstall', help='Uninstall Windows service')
    uninstall_parser.add_argument('--config', default='config.ini', help='Configuration file')
    
    run_parser = subparsers.add_parser('run', help='Run in CLI mode')
    run_parser.add_argument('--config', default='config.ini', help='Configuration file')
    
    config_parser = subparsers.add_parser('config', help='Configure service settings')
    config_parser.add_argument('--source', help='Source directory')
    config_parser.add_argument('--dest', help='Destination directory')
    config_parser.add_argument('--backup-location', help='Backup location')
    config_parser.add_argument('--max-backups', type=int, help='Maximum number of backups')
    config_parser.add_argument('--backup-interval', type=int, help='Backup interval in minutes')
    config_parser.add_argument('--compression', type=int, help='Compression level (1-9)')
    config_parser.add_argument('--config', default='config.ini', help='Configuration file')
    
    args = parser.parse_args()
    
    if args.command == 'install':
        service = SyncService(args.config)
        service.install_service()
    elif args.command == 'uninstall':
        service = SyncService(args.config)
        service.uninstall_service()
    elif args.command == 'run':
        service = SyncService(args.config)
        service.run_cli()
    elif args.command == 'config':
        service = SyncService(args.config)
        config = service.config
        
        # 检查是否有命令行参数，如果没有则进入交互式配置
        has_args = any([args.source, args.dest, args.backup_location, 
                       args.max_backups is not None, 
                       args.backup_interval is not None, 
                       args.compression is not None])
        
        if not has_args:
            # 交互式配置
            print("=== Interactive Configuration ===")
            print("Press Enter to keep current value, or enter a new value.")
            print()
            
            # 获取当前配置值
            current_source = config['sync']['source']
            current_dest = config['sync']['dest']
            current_backup_location = config['backup']['location']
            current_max_backups = config['backup']['max_backups']
            current_backup_interval = config['backup']['interval']
            current_compression = config['backup']['compression']
            
            # 交互式输入
            new_source = input(f"Source directory [{current_source}]: ")
            if new_source:
                config['sync']['source'] = new_source
            
            new_dest = input(f"Destination directory [{current_dest}]: ")
            if new_dest:
                config['sync']['dest'] = new_dest
            
            new_backup_location = input(f"Backup location [{current_backup_location}]: ")
            if new_backup_location:
                config['backup']['location'] = new_backup_location
            
            new_max_backups = input(f"Maximum backups [{current_max_backups}]: ")
            if new_max_backups:
                try:
                    config['backup']['max_backups'] = str(int(new_max_backups))
                except ValueError:
                    print("Invalid value, keeping current setting.")
            
            new_backup_interval = input(f"Backup interval (minutes) [{current_backup_interval}]: ")
            if new_backup_interval:
                try:
                    config['backup']['interval'] = str(int(new_backup_interval))
                except ValueError:
                    print("Invalid value, keeping current setting.")
            
            new_compression = input(f"Compression level (1-9) [{current_compression}]: ")
            if new_compression:
                try:
                    level = int(new_compression)
                    if 1 <= level <= 9:
                        config['backup']['compression'] = str(level)
                    else:
                        print("Compression level must be between 1-9, keeping current setting.")
                except ValueError:
                    print("Invalid value, keeping current setting.")
        else:
            # 命令行参数配置
            if args.source:
                config['sync']['source'] = args.source
            if args.dest:
                config['sync']['dest'] = args.dest
            if args.backup_location:
                config['backup']['location'] = args.backup_location
            if args.max_backups is not None:
                config['backup']['max_backups'] = str(args.max_backups)
            if args.backup_interval is not None:
                config['backup']['interval'] = str(args.backup_interval)
            if args.compression is not None:
                config['backup']['compression'] = str(args.compression)
        
        # 保存配置
        with open(args.config, 'w') as f:
            config.write(f)
        print()
        print(f"Configuration updated: {args.config}")
        print()
        print("Current configuration:")
        print(f"Source: {config['sync']['source']}")
        print(f"Destination: {config['sync']['dest']}")
        print(f"Backup location: {config['backup']['location']}")
        print(f"Max backups: {config['backup']['max_backups']}")
        print(f"Backup interval: {config['backup']['interval']} minutes")
        print(f"Compression level: {config['backup']['compression']}")
    else:
        parser.print_help()

if __name__ == '__main__':
    main()
