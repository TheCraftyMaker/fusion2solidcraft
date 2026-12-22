# Add a feature type

Each feature type has its own files in the add-in, the schema and the mappers. A new type does not change a shared file.

1. In the add-in, create `addin/FusionBundleExport/fusion_bundle_export/features/<type>.py`. Write a function
   `register(readers)`. Call `readers.add("<Type>", read=..., picks=[...])`. The function `read(reader, feature)` returns the
   properties record. Each pick is an `(attribute, role)` pair. Both arguments are optional. The add-in finds the new module
   by itself. A module name that starts with `_` is not registered.
2. In the converter, create `converter/fusion2solidcraft/schema/features/<type>.schema.json`. The file has the keys
   `feature_type`, `properties` (the schema of the properties record) and, if needed, `definitions`.
   `json_schema.load_schema("feature")` joins the file with `schema/feature.schema.json`. The shared definitions `expression`,
   `linked_feature` and `construction_definition` are in that base file.
3. In the converter, create a mapper module in `converter/fusion2solidcraft/mappers/` with a function `register(mappers)`.
   The function sets `mappers["<Type>"]` to the mapper. The converter finds the new module by itself. A module without
   `register` is a helper and is not registered. A type that two modules register stops the converter at import.
4. Add tests for each step. The suite then shows that the three parts agree.
