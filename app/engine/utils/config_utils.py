# Copyright (c) 2025 Beijing Volcano Engine Technology Co., Ltd. and/or its affiliates.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from typing import TypeVar
from pydantic import BaseModel

ConfigModel = TypeVar("ConfigModel", bound=BaseModel)


def _merge_configs(target_config: ConfigModel, source_config: ConfigModel) -> ConfigModel:
    """
    Intelligent merging of two configuration objects, updating only non empty properties

    Args:
        target_config: Target configuration object
        source_config: Source configuration object

    Returns:
        AgentConfig: Merged configuration object
    """
    # Create a copy of the target configuration
    merged_config = target_config.model_copy(deep=True)

    # Iterate over all fields in the source configuration
    for field_name in source_config.model_fields_set:
        update_value = getattr(source_config, field_name)

        # Skip None values
        if update_value is None:
            continue

        # Recursively merge nested models
        if hasattr(update_value, 'model_fields'):
            base_value = getattr(merged_config, field_name)

            # Recursively merge nested models
            if base_value is not None:
                merged_nested = _merge_configs(base_value, update_value)
                setattr(merged_config, field_name, merged_nested)
            else:
                setattr(merged_config, field_name, update_value)

        # Merge lists
        elif isinstance(update_value, list):
            # Merge lists
            if update_value:
                setattr(merged_config, field_name, update_value)

        # Merge dictionaries
        elif isinstance(update_value, dict):
            # Merge dictionaries
            if update_value:
                setattr(merged_config, field_name, update_value)

        # Merge other basic types
        else:
            setattr(merged_config, field_name, update_value)

    return merged_config
