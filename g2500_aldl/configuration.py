"""ALDLai's versioned TOML application and per-ECM vehicle configuration."""
from dataclasses import dataclass
from pathlib import Path
try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from .logging_io import documents_directory
from .decoder import DecoderConfig


def default_config_path():
    return documents_directory() / 'ALDLai' / 'config.toml'


def ensure_user_configuration(path=None):
    """Seed missing first-run files from bundled defaults; never overwrite edits."""
    path=Path(path or default_config_path())
    source=Path(__file__).resolve().parents[1]/'config'
    path.parent.mkdir(parents=True,exist_ok=True)
    profiles=path.parent/'profiles'
    profiles.mkdir(exist_ok=True)
    for original,destination in [
        *((source/'profiles'/name,profiles/name) for name in ('16146299.toml','1227747.toml')),
        (source/'config.portable.toml',path),
    ]:
        if destination.exists():continue
        content=original.read_bytes()
        try:
            with destination.open('xb') as stream:
                stream.write(content)
        except FileExistsError:
            pass
    return path


def read_toml(path):
    with Path(path).open('rb') as stream:
        return tomllib.load(stream)


@dataclass(frozen=True)
class AppConfig:
    profile_path: Path
    vehicle: dict
    ecu: dict
    decoder: DecoderConfig
    serial_number: str
    baudrate: int

    @classmethod
    def load(cls, path=None):
        if path is None:
            path=ensure_user_configuration()
        path = Path(path or default_config_path())
        data = read_toml(path)
        if data.get('format_version') != 1:
            raise ValueError('Unsupported ALDLai configuration version')
        profile_path = (path.parent / data['active_profile']).resolve()
        profile = read_toml(profile_path)
        if profile.get('format_version') != 1:
            raise ValueError('Unsupported ALDLai profile version')
        decoder = profile['decoder']
        if not decoder.get('implemented') or decoder['winaldl_profile'] not in ('16144288','1227747'):
            raise ValueError('This vehicle profile requires a decoder not implemented by this core')
        selected = DecoderConfig(data_standard=decoder.get('data_standard','a179'))
        if selected.profile != decoder['winaldl_profile']:
            raise ValueError('Decoder standard does not match the selected ECM profile')
        if decoder.get('frame_bytes',selected.frame_length) != selected.frame_length:
            raise ValueError('Frame length does not match decoder standard')
        transport = data['transport']
        if transport['backend'] != 'ft232r_d2xx':
            raise ValueError('Only FT232R D2XX is configured')
        serial = transport['serial_number']
        baud = transport['baudrate']
        if not isinstance(serial, str) or not serial or type(baud) is not int or baud <= 0:
            raise ValueError('Invalid FT232R transport settings')
        return cls(profile_path, profile['vehicle'], profile['ecu'],
                   DecoderConfig(decoder['tps_min_voltage'], decoder['tps_max_voltage'],
                                 decoder.get('data_standard','a179')),
                   serial, baud)

    @property
    def title(self):
        v = self.vehicle
        return f"{v['year']} {v['make']} {v['model']}  |  {v['engine']}  |  ALDLai"
