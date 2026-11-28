# Aalto_Woods: FireTwins-generated vs firemodels/fds Validation input files

## spruce_flaming_25.fds  -  0 real, 28 benign

    benign  ours only         MESH#1                                     ID=MESH
    benign  ours only         TIME                                       T_BEGIN=0
    benign  ours only         MISC                                       GVEC=0,0,-9.81
    benign  ours only         MISC                                       HUMIDITY=40
    benign  ours only         MISC                                       TURBULENCE_MODEL=DEARDORFF
    benign  ours only         SURF SAMPLE                                COLOR=GRAY
    benign  ours only         SURF SAMPLE                                GEOMETRY=CARTESIAN
    benign  ours only         DUMP                                       SMOKE3D=False
    benign  ours only         DEVC HRRPUA                                INITIAL_STATE=False
    benign  ours only         DEVC HRRPUA                                TRIP_DIRECTION=1
    benign  ours only         DEVC MLRPUA                                INITIAL_STATE=False
    benign  ours only         DEVC MLRPUA                                TRIP_DIRECTION=1
    benign  ours only         REAC#1 PYROLYZATE                          CO_YIELD=0
    benign  ours only         REAC#1 PYROLYZATE                          EPUMO2=13100
    benign  ours only         REAC#1 PYROLYZATE                          ID=WOOD_PYROLYZATE
    benign  ours only         VENT OPEN MB YMIN                          ID=OPEN_YMIN
    benign  ours only         VENT OPEN MB YMAX                          ID=OPEN_YMAX
    benign  ours only         VENT OPEN MB XMIN                          ID=OPEN_XMIN
    benign  ours only         VENT OPEN MB XMAX                          ID=OPEN_XMAX
    benign  ours only         VENT OPEN MB ZMAX                          ID=OPEN_ZMAX
    benign  ours only         VENT SAMPLE XB -0.05,0.05,-0.05,0.05,0,0   ID=SPECIMEN
    benign  ours only         MATL CERAMIC                               EMISSIVITY=0.9
    benign  differs           RAMP WOOD_K                                same curve within 0.25 % (2 vs 2 points)
    benign  differs           RAMP KC_RAMP                               same curve within 0.00 % (6 vs 6 points)
    benign  differs           RAMP CHAR_K                                same curve within 0.00 % (2 vs 2 points)
    benign  differs           RAMP WOOD_CP                               same curve within 0.02 % (3 vs 3 points)
    benign  differs           RAMP CHAR_CP                               same curve within 0.00 % (16 vs 16 points)
    benign  only in ours      RADI                                       
