import yaml
import os
from filelock import FileLock

# CONFIG_PATH = "config.yaml"
# CONFIG_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "config.yaml")
home_dir = os.path.expanduser("~")

# for testing WINDOWS
home_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "..")
    # os.path.join(os.path.dirname(__file__), "..")
)

controller_dir = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
    # os.path.join(os.path.dirname(__file__), "..")
)

CONFIG_PATH = home_dir + "/config.yaml"
LOCK_PATH = CONFIG_PATH + ".lock"

def _fsync_directory(path):
    directory = os.path.dirname(path) or "."
    try:
        if os.name == "nt":
            return
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    except OSError:
        pass


def _load_yaml(path):
    with open(path, 'r', encoding='utf-8') as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict):
        raise ValueError("YAML root must be a dictionary")
    return config


def retrieve_yaml_file():
    backup_path = CONFIG_PATH + ".bak"
    try:
        with FileLock(LOCK_PATH):
            if os.path.exists(CONFIG_PATH):
                try:
                    return _load_yaml(CONFIG_PATH)
                except Exception as e:
                    print(f"⚠️ Corrupt config, trying backup: {e}")

            if os.path.exists(backup_path):
                try:
                    config = _load_yaml(backup_path)
                    print("⚠️ Restored configuration from backup")
                    return config
                except Exception as e:
                    print(f"⚠️ Backup config is also invalid: {e}")
    except Exception as e:
        print(f"⚠️ Error reading YAML file: {e}")

    return {}


def retrieve_influxdb_config():
    backup_path = controller_dir + "/influxdb.yaml" + ".bak"
    try:
        with FileLock(controller_dir + "/influxdb.yaml.lock"):
            if os.path.exists(controller_dir + "/influxdb.yaml"):
                try:
                    return _load_yaml(controller_dir + "/influxdb.yaml")
                except Exception as e:
                    print(f"⚠️ Corrupt config, trying backup: {e}")

            if os.path.exists(backup_path):
                try:
                    config = _load_yaml(backup_path)
                    print("⚠️ Restored configuration from backup")
                    return config
                except Exception as e:
                    print(f"⚠️ Backup config is also invalid: {e}")
    except Exception as e:
        print(f"⚠️ Error reading YAML file: {e}")

    return {}

#   YAML functions
# def update_yaml_flag(TAGlvl1, TAGlvl2, value):
#     try:
#         with FileLock(LOCK_PATH):
#             with open(CONFIG_PATH, 'r') as f:
#                 config = yaml.safe_load(f) or {}

#             # Check of de eerste en tweede tag bestaan
#             if TAGlvl1 not in config or TAGlvl2 not in config[TAGlvl1]:
#                 raise KeyError(f"'{TAGlvl1}' or '{TAGlvl2}' not found in config")

#             # Pas de waarde aan
#             config[TAGlvl1][TAGlvl2] = value

#             # Schrijf het bestand terug
#             with open(CONFIG_PATH, 'w') as f:
#                 yaml.safe_dump(config, f, default_flow_style=False)

#     except Exception as e:
#         print(f"⚠️ Failed to update config: {e}")


def update_yaml_flag(TAGlvl1, TAGlvl2, value):
    tmp_path = CONFIG_PATH + ".tmp"
    backup_path = CONFIG_PATH + ".bak"
    try:
        with FileLock(LOCK_PATH):
            if os.path.exists(CONFIG_PATH):
                config = _load_yaml(CONFIG_PATH)
            else:
                config = {}

            if TAGlvl1 not in config or TAGlvl2 not in config[TAGlvl1]:
                raise KeyError(f"'{TAGlvl1}' or '{TAGlvl2}' not found in config")

            config[TAGlvl1][TAGlvl2] = value

            with open(tmp_path, 'w', encoding='utf-8') as f:
                yaml.safe_dump(config, f, default_flow_style=False, sort_keys=False)
                f.flush()
                os.fsync(f.fileno())

            backup_tmp = backup_path + ".tmp"
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, 'rb') as source, open(backup_tmp, 'wb') as target:
                    target.write(source.read())
                    target.flush()
                    os.fsync(target.fileno())
                os.replace(backup_tmp, backup_path)

            os.replace(tmp_path, CONFIG_PATH)
            _fsync_directory(CONFIG_PATH)

    except Exception as e:
        print(f"⚠️ Failed to update config: {e}")
        for path in (tmp_path, backup_path + ".tmp"):
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError:
                    pass


#   Function to check if any other script is running
def get_activity_status(ignore=None):
    try:
        config = retrieve_yaml_file()

        # Get the 'activity'-section from the config, defaulting to an empty dict if not present
        activity = (config or {}).get("activity") or {}

        for key, value in activity.items():
            if value == 1 and key != ignore:
                script_name = os.path.basename(__file__)
                print(f"⚠️ Activity active: script={script_name}, key={key}, value={value}")
                return 1

        return 0
    except Exception as e:
        print(f"⚠️ Error occurred: {e}")
        return 1


def get_sensor_req_status():
    try:
        config = retrieve_yaml_file()
        requests = (config or {}).get("sensor_requests") or {}

        for key, value in requests.items():
            if "req" in key and value == 1:
                return 1

        return 0
    except Exception as e:
        print(f"⚠️ Error occurred: {e}")
        return 0