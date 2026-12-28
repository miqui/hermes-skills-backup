# Manifest-only Crossplane bundle output

Use this reference when the user asks for YAML files only, especially for a standard Crossplane project layout.

## Default file set

When the request names a Crossplane project layout without asking for extra docs, the default deliverable is:

1. `providers.yaml`
2. `functions.yaml`
3. `provider-config.yaml`
4. `xrd.yaml`
5. `composition.yaml`
6. `xr.yaml`

For a cluster still on v1-style XRDs with claims, the last file is `claim.yaml`.

## Output rules

- Keep the response focused on the YAML manifests.
- Do not add README edits, repo publishing, PR creation, or ancillary documentation.
- If something cannot be fully automated in the manifests, leave a concise placeholder or comment at the relevant manifest location instead of expanding the scope.
- Ensure resource counts, names, parameters, status fields, and connection-secret keys described in comments match the actual YAML.

## Crossplane-specific checks

- Provider package names and apiVersions match the targeted provider family.
- `ProviderConfig` or `ClusterProviderConfig` kind and name match every managed resource reference.
- XRD schema required fields, defaults, and names align with composition patches.
- Composition patches reference valid XR field paths.
- Any unresolved IRSA/OIDC trust relationship is marked as a placeholder rather than presented as finished automation.
- The example XR (or claim) uses the API and fields actually defined by the XRD.

## Anti-patterns

- Adding explanatory prose that implies resources or behaviors not encoded in the manifests.
- Creating extra project files when the user asked for YAML only.
- Treating architecture notes as permission to drift away from the requested file set.
