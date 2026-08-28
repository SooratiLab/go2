# Citations and technical attribution

This file records external algorithms, research ideas, software, and inherited
project work used by this repository. It is intended to make a later technical
report easier to audit and reference. An entry means the source influenced or
supports the named code; it does not imply that this repository exactly
reproduces every detail of the cited method.

When adding a research-derived feature, record:

1. the full source and a stable DOI or project link;
2. the files or subsystem it influenced;
3. whether the implementation is reproduced, adapted, or only conceptually
   related; and
4. any important difference that prevents direct comparison with the paper.

Suggested BibTeX keys are given in brackets.

## Moving-object perception

### Sliding-window visibility and cluster recovery [`li2026doflio`]

X. Li and T. Zhang, “DOF-LIO: LiDAR–Inertial Odometry With Lightweight
Dynamic Object Filter,” *IEEE Transactions on Instrumentation and
Measurement*, vol. 75, article 2504210, 2026.
[doi:10.1109/TIM.2026.3666055](https://doi.org/10.1109/TIM.2026.3666055).

Used by:

- `perception/temporal_consensus.py`
- the default-off experimental path in `perception/online_perception_node.py`
- `evaluation/compare_temporal_consensus.py`

Relationship: **adapted experimental component**. The code adopts the paper's
sliding-window principle but applies it as a rejection-only vote after this
project's world-frame nearest-neighbor detector, rather than reproducing
DOF-LIO's body-frame range-image detector or modifying FastLIO registration.
The paper's Patchwork++ ground segmentation, radius outlier filtering,
voxel-connected clustering, full-cluster recovery, and pre-registration
dynamic-point removal are not implemented. Full-cluster recovery remains
interesting, but is unsafe to transfer before ground separation is validated
on a pitching quadruped over ramps and stairs.

### Point-grid-point dynamic removal [`wang2025pgpdor`]

S. Wang, Z. Sun, H. Xue, B. Liu, H. Fu, and Y. Luo, “PGP-DOR: A
Point-Grid-Point Scheme for Efficient Dynamic Object Removal,” *IEEE Robotics
and Automation Letters*, vol. 10, no. 12, pp. 12780–12787, 2025.
[doi:10.1109/LRA.2025.3626227](https://doi.org/10.1109/LRA.2025.3626227).

Used by `perception/temporal_consensus.py` as support for comparing a point
against several temporal neighbors. Relationship: **adapted concept only**.
The BEV terrain model, log-odds state, bidirectional decay, NDT spatial
features, Bayesian generalized kernel inference, and point-grid-point height
classification are not reproduced. The paper explicitly assumes
automotive-style terrain and bounds dynamic objects between terrain and nearby
obstacle heights; that assumption is inappropriate for this project's
quadruped on ramps, stairs, and near overhanging geometry.

### High-confidence free-space detection [`schmid2023dynablox`]

L. Schmid, O. Andersson, A. Sulser, P. Pfreundschuh, and R. Siegwart,
“Dynablox: Real-Time Detection of Diverse Dynamic Objects in Complex
Environments,” *IEEE Robotics and Automation Letters*, vol. 8, no. 10,
pp. 6259–6266, 2023.
[doi:10.1109/LRA.2023.3305239](https://doi.org/10.1109/LRA.2023.3305239).

Used by:

- `perception/free_space.py`
- the default-off experimental path in `perception/online_perception_node.py`
- `evaluation/compare_free_space_detector.py`

Relationship: **adapted experimental implementation**. The code adopts the
paper's high-confidence free-space intrusion cue, temporal burn-in, spatial
support, sparsity buffer, persistent-occupancy reset, and dynamic-seed
neighborhood. It does not port the authors' ROS 1/Voxblox implementation or
construct a TSDF. Repeated direct ray traversals form a sparse world-frame
voxel map, and the result gates this project's established detector rather
than replacing it. Initial one-scan screening preserves the known baseline
track and halves candidate points, but adds substantial runtime and has no
labelled accuracy evidence.

### Point-stream moving-event detection [`wu2024mdetector`]

H. Wu, Y. Li, W. Xu, F. Kong, and F. Zhang, “Moving Event Detection from
LiDAR Point Streams,” *Nature Communications*, vol. 15, article 345, 2024.
[doi:10.1038/s41467-023-44554-8](https://doi.org/10.1038/s41467-023-44554-8).

Reference implementation:
[hku-mars/M-detector](https://github.com/hku-mars/M-detector).

Used by:

- `perception/multi_depth_events.py`
- the default-off path in `evaluation/offline_pipeline.py`
- `evaluation/compare_multi_depth_detector.py`

Relationship: **adapted experimental implementation**. The prototype retains
several pose-attached depth images and implements repeated crossing,
approaching, and receding depth-order evidence, recent stationary-map
consistency, and same-voxel event recovery. It does not copy or link the
released GPL-2.0 ROS 1 implementation. Stored Mid-360 exports provide one
timestamp per scan rather than per point, so the adaptation runs at scan rate
and omits the original point-arrival latency and full ground-aware region
growth. Its exact-ground-truth screen improves moving-walker latency but fails
the sloped-surface guard and remains disabled outside offline evaluation.

### Efficient void-space mapping [`duberg2024dufomap`]

D. Duberg, Q. Zhang, M. Jia, and P. Jensfelt, “DUFOMap: Efficient Dynamic
Awareness Mapping,” *IEEE Robotics and Automation Letters*, vol. 9, no. 6,
pp. 5038–5045, 2024.
[doi:10.1109/LRA.2024.3387658](https://doi.org/10.1109/LRA.2024.3387658).

Reference implementation:
[KTH-RPL/dufomap](https://github.com/KTH-RPL/dufomap).

Relationship: **research candidate, not yet implemented**. DUFOMap uses ray
casting to mark fully observed empty regions and later labels points entering
those regions as dynamic. It is a lighter alternative to the TSDF-based
Dynablox direction already screened here, but its map-cleaning objective is
less directly aligned with low-latency stop detection than M-detector.

### Learned polar-BEV moving-object segmentation [`zhou2023motionbev`]

B. Zhou, J. Xie, Y. Pan, J. Wu, and C. Lu, “MotionBEV: Attention-Aware Online
LiDAR Moving Object Segmentation with Bird's Eye View Based Appearance and
Motion Features,” *IEEE Robotics and Automation Letters*, vol. 8, no. 12,
pp. 8074–8081, 2023.
[doi:10.1109/LRA.2023.3325687](https://doi.org/10.1109/LRA.2023.3325687).

Relationship: **research alternative, not implemented**. MotionBEV combines
appearance with consecutive-frame height differences in a polar bird's-eye
view and reports a separate solid-state, non-repetitive LiDAR dataset. It is
useful evidence that irregular scans need sensor-aware spatiotemporal
representations, but its learned CUDA/PyTorch pipeline and training-data
requirements are a much larger deployment change than the model-based
methods above.

### Heterogeneous LiDAR MOS dataset [`lim2024helimos`]

H. Lim, S. Jang, B. Mersch, J. Behley, H. Myung, and C. Stachniss,
“HeLiMOS: A Dataset for Moving Object Segmentation in 3D Point Clouds From
Heterogeneous LiDAR Sensors,” arXiv:2408.06328, 2024.
[arXiv:2408.06328](https://arxiv.org/abs/2408.06328).

Relationship: **evaluation context only**. HeLiMOS includes point-wise moving
object labels for heterogeneous sensors, including a solid-state Livox Avia,
and motivates testing raw-scan methods against irregular scan patterns rather
than assuming spinning-LiDAR behavior transfers. The cloned
`HeLiMOS-PointCloud-Toolbox` is a data synchronization, merge, propagation,
and visualization utility; no detector code from it is used here. Its Livox
data is a promising external benchmark once converted into this pipeline's
one-scan/pose input format, but it is not Mid-360 hardware validation.

### Occlusion accumulation in a range image [`kim2025occlusion`]

J. Kim, H. Kim, C. Oh, C. Kim, and H. J. Kim, “Real-Time Moving Object
Detection for 3-D LiDAR Using Occlusion Accumulation in Range Image,” *IEEE
Transactions on Instrumentation and Measurement*, vol. 74, article 8505516,
2025. [doi:10.1109/TIM.2025.3545840](https://doi.org/10.1109/TIM.2025.3545840).

Used by:

- `perception/occlusion_accumulation.py`
- the default-off experimental path in `perception/online_perception_node.py`
- `evaluation/compare_occlusion_detector.py`
- the earlier one-frame visibility reasoning in `perception/range_image.py`

Relationship: **adapted experimental implementation**. The code adopts
spherical range images, short-gap completion, pose-compensated temporal
occlusion, range-proportional activation, and clearing on background
reappearance. It is not a reproduction of the authors’ released method:

- inputs are FastLIO world-frame Mid-360 clouds rather than the paper’s
  organized automotive LiDAR scans;
- the established offline PCD frames combine ten scans acquired from
  different poses; a separate one-scan export is used for the more valid
  experimental comparison;
- ground segmentation and full-object range-image expansion are not yet
  implemented;
- the paper's truncation ratios are only starting values, with additional
  absolute floors and a coarser reconstructed grid for Mid-360 sparsity; and
- the output still uses this project’s existing DBSCAN and centroid tracker.

Aggregate-frame screening is negative. One lightweight per-scan trajectory is
promising but unlabelled and is not evidence of paper-level accuracy. See
[LiDAR evaluation](evaluation/README.md).

### Multi-resolution range-image map cleaning [`kim2020removert`]

G. Kim and A. Kim, “Remove, then Revert: Static Point Cloud Map Construction
Using Multiresolution Range Images,” in *2020 IEEE/RSJ International
Conference on Intelligent Robots and Systems (IROS)*, pp. 10758–10765, 2020.
[project repository](https://github.com/gisbi-kim/removert).

Mentioned by `perception/range_image.py` as background for comparing map and
scan visibility in spherical range images. Relationship: **conceptual
inspiration only**. This repository's one-frame gate is a smaller online
test; it neither constructs a cleaned static map nor implements the paper's
remove-and-revert stages.

### ERASOR [`lim2021erasor`]

H. Lim, S. Hwang, and H. Myung, “ERASOR: Egocentric Ratio of Pseudo
Occupancy-Based Dynamic Object Removal for Static 3D Point Cloud Map
Building,” *IEEE Robotics and Automation Letters*, vol. 6, no. 2,
pp. 2272–2280, 2021.
[arXiv:2103.04316](https://arxiv.org/abs/2103.04316).

Mentioned by `perception/range_image.py` as related dynamic-map-removal work.
Relationship: **conceptual context only**; the pseudo-occupancy ratio and map
cleaning pipeline are not implemented here.

### DBSCAN [`ester1996dbscan`]

M. Ester, H.-P. Kriegel, J. Sander, and X. Xu, “A Density-Based Algorithm for
Discovering Clusters in Large Spatial Databases with Noise,” in *Proceedings
of the Second International Conference on Knowledge Discovery and Data
Mining (KDD-96)*, 1996, pp. 226–231.

Used by `perception/tracking.py` through scikit-learn’s `DBSCAN` to turn moved
points into spatial clusters. Relationship: **library use of the published
algorithm**, with metre-valued `eps` and a minimum point count tuned for sparse
FastLIO output.

## Tracking and assignment

### Kalman filtering [`kalman1960`]

R. E. Kalman, “A New Approach to Linear Filtering and Prediction Problems,”
*Journal of Basic Engineering*, vol. 82, no. 1, pp. 35–45, 1960.
[doi:10.1115/1.3662552](https://doi.org/10.1115/1.3662552).

Used by `perception/tracking.py`. Relationship: **small project-specific
implementation** of a discrete constant-velocity linear Kalman filter for
centroid position and velocity; not copied from a third-party filter library.

### Linear sum assignment [`crouse2016assignment`]

D. F. Crouse, “On Implementing 2D Rectangular Assignment Algorithms,” *IEEE
Transactions on Aerospace and Electronic Systems*, vol. 52, no. 4,
pp. 1679–1696, 2016.
[doi:10.1109/TAES.2016.140952](https://doi.org/10.1109/TAES.2016.140952).

Used by `perception/tracking.py` and `merge/shared_tracks.py` through
`scipy.optimize.linear_sum_assignment`, whose documentation describes a
modified Jonker–Volgenant algorithm and cites Crouse. Relationship:
**third-party library algorithm**, commonly referred to in this project’s
documentation as globally optimal or Hungarian assignment.

## Multi-dog spatial alignment

### Optimal rigid rotation [`kabsch1976`]

W. Kabsch, “A Solution for the Best Rotation to Relate Two Sets of Vectors,”
*Acta Crystallographica Section A*, vol. 32, pp. 922–923, 1976.
[doi:10.1107/S0567739476001873](https://doi.org/10.1107/S0567739476001873).

### Least-squares similarity transformation [`umeyama1991`]

S. Umeyama, “Least-Squares Estimation of Transformation Parameters Between
Two Point Patterns,” *IEEE Transactions on Pattern Analysis and Machine
Intelligence*, vol. 13, no. 4, pp. 376–380, 1991.
[doi:10.1109/34.88573](https://doi.org/10.1109/34.88573).

Used by `merge/track_fusion.py` to refit a level-ground yaw and translation
between already-corresponded dog tracks. Relationship: **adapted closed-form
rigid alignment**; scale, roll, and pitch are deliberately fixed rather than
estimating the full similarity transform.

## LiDAR odometry and inherited project work

### FAST-LIO2 [`xu2022fastlio2`]

W. Xu, Y. Cai, D. He, J. Lin, and F. Zhang, “FAST-LIO2: Fast Direct
LiDAR-Inertial Odometry,” *IEEE Transactions on Robotics*, vol. 38, no. 4,
pp. 2053–2073, 2022.
[doi:10.1109/TRO.2022.3141876](https://doi.org/10.1109/TRO.2022.3141876).

Used as the upstream odometry/mapping system that produces `/Odometry` and
`/cloud_registered`. This repository packages and configures FAST_LIO_ROS2;
it does not claim authorship of the odometry algorithm.

### ROS 2 [`macenski2022ros2`]

S. Macenski, T. Foote, B. Gerkey, C. Lalancette, and W. Woodall, “Robot
Operating System 2: Design, Architecture, and Uses in the Wild,” *Science
Robotics*, vol. 7, no. 66, eabm6074, 2022.
[doi:10.1126/scirobotics.abm6074](https://doi.org/10.1126/scirobotics.abm6074).

Used as the message, node, launch, and DDS middleware framework for live
perception, response, export, and inter-dog processes.

### Kei Kheng Tan’s LiDAR work

The earlier lab projects are named `lidar-perception` and `ros2-go2`. They are
not assumed to be publicly cloneable dependencies of this repository.

Kei’s recording, export, FastLIO integration, frame-difference detection, and
two-dog field experiments are the direct starting point for this repository.
Files that port or compare with that work state the relationship locally.

## Core scientific software

### NumPy [`harris2020numpy`]

C. R. Harris, K. J. Millman, S. J. van der Walt, et al., “Array Programming
with NumPy,” *Nature*, vol. 585, pp. 357–362, 2020.
[doi:10.1038/s41586-020-2649-2](https://doi.org/10.1038/s41586-020-2649-2).

Used throughout for point-cloud, state-estimation, transform, and range-image
arrays.

### SciPy [`virtanen2020scipy`]

P. Virtanen, R. Gommers, T. E. Oliphant, et al., “SciPy 1.0: Fundamental
Algorithms for Scientific Computing in Python,” *Nature Methods*, vol. 17,
pp. 261–272, 2020.
[doi:10.1038/s41592-019-0686-2](https://doi.org/10.1038/s41592-019-0686-2).

Used for nearest-neighbour queries and linear sum assignment.

### scikit-learn [`pedregosa2011sklearn`]

F. Pedregosa, G. Varoquaux, A. Gramfort, et al., “Scikit-learn: Machine
Learning in Python,” *Journal of Machine Learning Research*, vol. 12,
pp. 2825–2830, 2011.
[JMLR article](https://www.jmlr.org/papers/v12/pedregosa11a.html).

Used for DBSCAN clustering.

### Matplotlib [`hunter2007matplotlib`]

J. D. Hunter, “Matplotlib: A 2D Graphics Environment,” *Computing in Science
& Engineering*, vol. 9, no. 3, pp. 90–95, 2007.
[doi:10.1109/MCSE.2007.55](https://doi.org/10.1109/MCSE.2007.55).

Used by evaluation and merge scripts to generate report artifacts.

## Communication and integrity standards

### HMAC [`rfc2104`]

H. Krawczyk, M. Bellare, and R. Canetti, “HMAC: Keyed-Hashing for Message
Authentication,” RFC 2104, 1997.
[doi:10.17487/RFC2104](https://doi.org/10.17487/RFC2104).

Used by `merge/shared_tracks.py` to authenticate inter-dog UDP track packets.
It provides integrity/authentication, not encryption.

### User Datagram Protocol [`rfc768`]

J. Postel, “User Datagram Protocol,” RFC 768, 1980.
[doi:10.17487/RFC0768](https://doi.org/10.17487/RFC0768).

Used by `merge/track_exchange_node.py` for the explicit low-bandwidth
peer-to-peer exchange while ROS DDS remains confined to the wired interface.
