from fastapi import HTTPException
from typing import List, Dict, Any, Optional
import tempfile
import os
from models.responses import PinInfo

# Global state for pins availability
try:
    import pins
    PINS_AVAILABLE = True
except ImportError:
    PINS_AVAILABLE = False
    pins = None

class PinService:
    """Service for managing Posit Connect pins operations"""

    @staticmethod
    def get_pins_board():
        """Get Posit Connect pins board with proper error handling"""
        if not PINS_AVAILABLE:
            raise HTTPException(500, "Pins package not available. Install with: pip install pins")

        try:
            # pins.board_connect() automatically detects Posit Connect environment
            board = pins.board_connect()
            return board
        except Exception as e:
            raise HTTPException(500, f"Failed to connect to pins board: {str(e)}")

    @staticmethod
    def list_pins() -> List[Dict[str, Any]]:
        """List available DuckDB pins"""
        board = PinService.get_pins_board()

        try:
            # Get all pins and filter for .duckdb files
            all_pins = board.pin_list()
            duckdb_pins = []

            for pin_name in all_pins:
                try:
                    meta = board.pin_meta(pin_name)

                    # Handle different metadata formats
                    if hasattr(meta, 'get'):
                        # Dictionary-like metadata
                        file_names = meta.get('file_names', [])
                        title = meta.get('title', pin_name)
                        description = meta.get('description', '')
                        created = meta.get('created')
                        file_size = meta.get('file_size')
                        owner = meta.get('user', {}).get('username', 'unknown') if isinstance(meta.get('user'), dict) else 'unknown'
                    else:
                        # Object with attributes
                        file_names = getattr(meta, 'file_names', [])
                        title = getattr(meta, 'title', pin_name)
                        description = getattr(meta, 'description', '')
                        created = getattr(meta, 'created', None)
                        file_size = getattr(meta, 'file_size', None)
                        owner = getattr(meta, 'user', {}).get('username', 'unknown') if hasattr(meta, 'user') else 'unknown'

                    # Check if pin contains .duckdb files
                    has_duckdb = any(fname.endswith('.duckdb') for fname in file_names)

                    if has_duckdb:
                        pin_info = {
                            "name": pin_name,
                            "title": title,
                            "description": description,
                            "created": created,
                            "file_size": file_size,
                            "owner": owner,
                            "file_names": file_names
                        }
                        duckdb_pins.append(pin_info)

                except Exception as e:
                    # Skip pins that can't be accessed
                    print(f"Warning: Could not access pin {pin_name}: {e}")
                    continue

            return duckdb_pins

        except Exception as e:
            raise HTTPException(500, f"Failed to list pins: {str(e)}")

    @staticmethod
    def list_all_pins() -> List[Dict[str, Any]]:
        """List all pins regardless of file type"""
        board = PinService.get_pins_board()

        try:
            all_pins = board.pin_list()
            pins_list = []

            for pin_name in all_pins:
                try:
                    meta = board.pin_meta(pin_name)

                    # Handle different metadata formats
                    if hasattr(meta, 'get'):
                        title = meta.get('title', pin_name)
                        description = meta.get('description', '')
                        created = meta.get('created')
                        file_size = meta.get('file_size')
                        owner = meta.get('user', {}).get('username', 'unknown') if isinstance(meta.get('user'), dict) else 'unknown'
                        file_names = meta.get('file_names', [])
                    else:
                        title = getattr(meta, 'title', pin_name)
                        description = getattr(meta, 'description', '')
                        created = getattr(meta, 'created', None)
                        file_size = getattr(meta, 'file_size', None)
                        owner = getattr(meta, 'user', {}).get('username', 'unknown') if hasattr(meta, 'user') else 'unknown'
                        file_names = getattr(meta, 'file_names', [])

                    pin_info = {
                        "name": pin_name,
                        "title": title,
                        "description": description,
                        "created": created,
                        "file_size": file_size,
                        "owner": owner,
                        "file_names": file_names
                    }
                    pins_list.append(pin_info)

                except Exception as e:
                    print(f"Warning: Could not access pin {pin_name}: {e}")
                    continue

            return pins_list

        except Exception as e:
            raise HTTPException(500, f"Failed to list all pins: {str(e)}")

    @staticmethod
    def get_detailed_pins() -> List[Dict[str, Any]]:
        """Get detailed information for all pins"""
        board = PinService.get_pins_board()

        try:
            all_pins = board.pin_list()
            detailed_pins = []

            for pin_name in all_pins:
                try:
                    meta = board.pin_meta(pin_name)

                    # Convert metadata to dictionary format
                    if hasattr(meta, 'get'):
                        meta_dict = dict(meta)
                    else:
                        meta_dict = {
                            'name': pin_name,
                            'title': getattr(meta, 'title', pin_name),
                            'description': getattr(meta, 'description', ''),
                            'created': getattr(meta, 'created', None),
                            'file_size': getattr(meta, 'file_size', None),
                            'file_names': getattr(meta, 'file_names', []),
                            'user': getattr(meta, 'user', {}),
                        }

                    # Add computed fields
                    file_names = meta_dict.get('file_names', [])
                    meta_dict['has_duckdb'] = any(fname.endswith('.duckdb') for fname in file_names)
                    meta_dict['file_count'] = len(file_names)

                    detailed_pins.append(meta_dict)

                except Exception as e:
                    print(f"Warning: Could not get detailed info for pin {pin_name}: {e}")
                    continue

            return detailed_pins

        except Exception as e:
            raise HTTPException(500, f"Failed to get detailed pins: {str(e)}")

    @staticmethod
    def download_pin(pin_name: str) -> str:
        """Download a pin and return the local path to the .duckdb file"""
        board = PinService.get_pins_board()

        try:
            # Create a temporary directory for downloads
            temp_dir = tempfile.mkdtemp(prefix="bmdexpress_pin_")

            # Download the pin to temporary directory
            local_path = board.pin_download(pin_name, temp_dir)

            # Find the .duckdb file in the downloaded content
            duckdb_file = None
            if os.path.isfile(local_path) and local_path.endswith('.duckdb'):
                duckdb_file = local_path
            elif os.path.isdir(local_path):
                # Look for .duckdb files in the directory
                for file in os.listdir(local_path):
                    if file.endswith('.duckdb'):
                        duckdb_file = os.path.join(local_path, file)
                        break

            if not duckdb_file or not os.path.exists(duckdb_file):
                raise HTTPException(404, f"No .duckdb file found in pin {pin_name}")

            return duckdb_file

        except Exception as e:
            raise HTTPException(500, f"Failed to download pin {pin_name}: {str(e)}")

    @staticmethod
    def validate_pin(pin_name: str) -> Dict[str, Any]:
        """Validate that a pin exists and contains a .duckdb file"""
        board = PinService.get_pins_board()

        try:
            # Check if pin exists
            all_pins = board.pin_list()
            if pin_name not in all_pins:
                return {
                    "valid": False,
                    "message": f"Pin '{pin_name}' not found",
                    "details": {"available_pins": all_pins[:10]}  # Show first 10 for reference
                }

            # Get pin metadata
            meta = board.pin_meta(pin_name)

            # Handle different metadata formats
            if hasattr(meta, 'get'):
                file_names = meta.get('file_names', [])
            else:
                file_names = getattr(meta, 'file_names', [])

            # Check for .duckdb files
            duckdb_files = [f for f in file_names if f.endswith('.duckdb')]

            if not duckdb_files:
                return {
                    "valid": False,
                    "message": f"Pin '{pin_name}' does not contain any .duckdb files",
                    "details": {
                        "file_names": file_names,
                        "file_count": len(file_names)
                    }
                }

            return {
                "valid": True,
                "message": f"Pin '{pin_name}' is valid and contains {len(duckdb_files)} .duckdb file(s)",
                "details": {
                    "duckdb_files": duckdb_files,
                    "total_files": len(file_names)
                }
            }

        except Exception as e:
            return {
                "valid": False,
                "message": f"Error validating pin '{pin_name}': {str(e)}",
                "details": None
            }

    @staticmethod
    def get_pin_info(pin_name: str) -> Dict[str, Any]:
        """Get detailed information about a specific pin"""
        board = PinService.get_pins_board()

        try:
            # Check if pin exists
            all_pins = board.pin_list()
            if pin_name not in all_pins:
                raise HTTPException(404, f"Pin '{pin_name}' not found")

            # Get pin metadata
            meta = board.pin_meta(pin_name)

            # Handle different metadata formats and convert to dict
            if hasattr(meta, 'get'):
                meta_dict = dict(meta)
            else:
                meta_dict = {
                    'name': pin_name,
                    'title': getattr(meta, 'title', pin_name),
                    'description': getattr(meta, 'description', ''),
                    'created': getattr(meta, 'created', None),
                    'file_size': getattr(meta, 'file_size', None),
                    'file_names': getattr(meta, 'file_names', []),
                    'user': getattr(meta, 'user', {}),
                }

            # Add computed fields
            file_names = meta_dict.get('file_names', [])
            duckdb_files = [f for f in file_names if f.endswith('.duckdb')]

            meta_dict['has_duckdb'] = len(duckdb_files) > 0
            meta_dict['duckdb_files'] = duckdb_files
            meta_dict['file_count'] = len(file_names)

            return meta_dict

        except HTTPException:
            raise
        except Exception as e:
            raise HTTPException(500, f"Failed to get pin info for '{pin_name}': {str(e)}")

    @staticmethod
    def is_pins_available() -> bool:
        """Check if pins package is available"""
        return PINS_AVAILABLE