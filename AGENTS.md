# Repository working principles

## Scope and ownership

- Keep `lidar`, `simulation`, `gazebo`, `provisioning`, and `control`
  independently usable. Do not introduce a shared runtime dependency merely
  because the projects now share a repository.
- Integrate projects through documented ROS topics, file formats, container
  interfaces, or operator procedures.
- Treat external SDKs, previous projects, recorded bags, and generated outputs
  as external inputs. Do not vendor them without a licence and maintenance
  decision.

## Safety

- Read-only behaviour is the default for robot-facing tools.
- Motion or configuration changes must be explicit, bounded, reversible where
  practical, and documented with preconditions and verification.
- Never add automatic motion resume behaviour after a safety stop.
- Never infer one robot's network, storage, firmware, or sensor configuration
  from another robot's audit.

## Documentation

- Write public documentation for a fresh clone. Local sibling paths may appear
  only as clearly labelled user-supplied examples, never as assumed content.
- Refer to external projects by repository name and permanent public URL when
  one is available. Name non-public inherited work without implying that a
  reader can clone it.
- Explain whether evidence came from hardware, recorded replay, simulation, or
  implementation-only checks.
- Keep the root README as a project map. Put setup, operation, and detailed
  troubleshooting in the relevant component.
- Comments should explain non-obvious safety, units, compatibility, or design
  reasoning rather than restating code.

## Verification

- Run the smallest relevant test while iterating, then the component's full
  maintained suite before finishing.
- Run `python3 scripts/check_docs.py` after editing public Markdown.
- Preserve units and coordinate frames at every LiDAR data boundary. Point
  clouds may use millimetres while ROS poses use metres.
- Do not weaken a reviewed simulation acceptance threshold to make a failing
  scenario pass. Record negative experimental results accurately.
- Do not commit bags, point-cloud exports, audit artifacts, credentials,
  virtual environments, build output, or machine-specific configuration.
