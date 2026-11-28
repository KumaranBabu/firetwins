# Atmospheric_Dispersion: FireTwins-generated vs firemodels/fds Validation input files

## plume_rise_1.fds  -  0 real, 45 benign

    benign  ours only         MESH#1                                     ID=M1
    benign  ours only         MULT MESH1                                 DX=0
    benign  ours only         MULT MESH1                                 DY=0
    benign  ours only         MULT MESH1                                 I_LOWER=0
    benign  ours only         MULT MESH1                                 I_UPPER=0
    benign  ours only         MULT MESH1                                 J_LOWER=0
    benign  ours only         MULT MESH1                                 J_UPPER=0
    benign  ours only         MULT MESH1                                 K_LOWER=0
    benign  ours only         MESH#2                                     ID=M2
    benign  ours only         MULT MESH2                                 DX=0
    benign  ours only         MULT MESH2                                 DY=0
    benign  ours only         MULT MESH2                                 I_LOWER=0
    benign  ours only         MULT MESH2                                 I_UPPER=0
    benign  ours only         MULT MESH2                                 J_LOWER=0
    benign  ours only         MULT MESH2                                 J_UPPER=0
    benign  ours only         MULT MESH2                                 K_LOWER=0
    benign  ours only         MESH#3                                     ID=M3
    benign  ours only         MULT MESH3                                 DY=0
    benign  ours only         MULT MESH3                                 I_LOWER=0
    benign  ours only         MULT MESH3                                 J_LOWER=0
    benign  ours only         MULT MESH3                                 J_UPPER=0
    benign  ours only         MULT MESH3                                 K_LOWER=0
    benign  ours only         TIME                                       T_BEGIN=0
    benign  ours only         MISC                                       GVEC=0,0,-9.81
    benign  ours only         MISC                                       HUMIDITY=40
    benign  ours only         MISC                                       TURBULENCE_MODEL=DEARDORFF
    benign  ours only         WIND                                       DIRECTION=270
    benign  ours only         WIND                                       Z_REF=10
    benign  ours only         VENT OPEN MB XMIN                          ID=OPEN_XMIN
    benign  ours only         VENT OPEN MB XMAX                          ID=OPEN_XMAX
    benign  ours only         VENT OPEN MB YMIN                          ID=OPEN_YMIN
    benign  ours only         VENT OPEN MB YMAX                          ID=OPEN_YMAX
    benign  ours only         VENT OPEN MB ZMAX                          ID=OPEN_ZMAX
    benign  ours only         PART TRACERS                               COLOR=BLUE
    benign  ours only         PART TRACERS                               DIAMETER=500
    benign  ours only         PART TRACERS                               DRAG_LAW=SPHERE
    benign  ours only         PART TRACERS                               N_STRATA=6
    benign  ours only         SURF TOP                                   BACKING=VOID
    benign  ours only         SURF TOP                                   GEOMETRY=CARTESIAN
    benign  ours only         OBST TOP XB -2,2,-2,2,0,75                 COLOR=GRAY
    benign  ours only         OBST TOP XB -2,2,-2,2,0,75                 ID=STACK
    benign  ours only         DEVC Z_CL                                  INITIAL_STATE=False
    benign  ours only         DEVC Z_CL                                  TRIP_DIRECTION=1
    benign  only in ours      DUMP                                       
    benign  only in ours      RADI                                       

## plume_rise_2.fds  -  0 real, 45 benign

    benign  ours only         MESH#1                                     ID=M1
    benign  ours only         MULT MESH1                                 DX=0
    benign  ours only         MULT MESH1                                 DY=0
    benign  ours only         MULT MESH1                                 I_LOWER=0
    benign  ours only         MULT MESH1                                 I_UPPER=0
    benign  ours only         MULT MESH1                                 J_LOWER=0
    benign  ours only         MULT MESH1                                 J_UPPER=0
    benign  ours only         MULT MESH1                                 K_LOWER=0
    benign  ours only         MESH#2                                     ID=M2
    benign  ours only         MULT MESH2                                 DX=0
    benign  ours only         MULT MESH2                                 DY=0
    benign  ours only         MULT MESH2                                 I_LOWER=0
    benign  ours only         MULT MESH2                                 I_UPPER=0
    benign  ours only         MULT MESH2                                 J_LOWER=0
    benign  ours only         MULT MESH2                                 J_UPPER=0
    benign  ours only         MULT MESH2                                 K_LOWER=0
    benign  ours only         MESH#3                                     ID=M3
    benign  ours only         MULT MESH3                                 DY=0
    benign  ours only         MULT MESH3                                 I_LOWER=0
    benign  ours only         MULT MESH3                                 J_LOWER=0
    benign  ours only         MULT MESH3                                 J_UPPER=0
    benign  ours only         MULT MESH3                                 K_LOWER=0
    benign  ours only         TIME                                       T_BEGIN=0
    benign  ours only         MISC                                       GVEC=0,0,-9.81
    benign  ours only         MISC                                       HUMIDITY=40
    benign  ours only         MISC                                       TURBULENCE_MODEL=DEARDORFF
    benign  ours only         WIND                                       DIRECTION=270
    benign  ours only         WIND                                       Z_REF=10
    benign  ours only         VENT OPEN MB XMIN                          ID=OPEN_XMIN
    benign  ours only         VENT OPEN MB XMAX                          ID=OPEN_XMAX
    benign  ours only         VENT OPEN MB YMIN                          ID=OPEN_YMIN
    benign  ours only         VENT OPEN MB YMAX                          ID=OPEN_YMAX
    benign  ours only         VENT OPEN MB ZMAX                          ID=OPEN_ZMAX
    benign  ours only         PART TRACERS                               COLOR=BLUE
    benign  ours only         PART TRACERS                               DIAMETER=500
    benign  ours only         PART TRACERS                               DRAG_LAW=SPHERE
    benign  ours only         PART TRACERS                               N_STRATA=6
    benign  ours only         SURF TOP                                   BACKING=VOID
    benign  ours only         SURF TOP                                   GEOMETRY=CARTESIAN
    benign  ours only         OBST TOP XB -2,2,-2,2,0,75                 COLOR=GRAY
    benign  ours only         OBST TOP XB -2,2,-2,2,0,75                 ID=STACK
    benign  ours only         DEVC Z_CL                                  INITIAL_STATE=False
    benign  ours only         DEVC Z_CL                                  TRIP_DIRECTION=1
    benign  only in ours      DUMP                                       
    benign  only in ours      RADI                                       

## plume_rise_3.fds  -  0 real, 45 benign

    benign  ours only         MESH#1                                     ID=M1
    benign  ours only         MULT MESH1                                 DX=0
    benign  ours only         MULT MESH1                                 DY=0
    benign  ours only         MULT MESH1                                 I_LOWER=0
    benign  ours only         MULT MESH1                                 I_UPPER=0
    benign  ours only         MULT MESH1                                 J_LOWER=0
    benign  ours only         MULT MESH1                                 J_UPPER=0
    benign  ours only         MULT MESH1                                 K_LOWER=0
    benign  ours only         MESH#2                                     ID=M2
    benign  ours only         MULT MESH2                                 DX=0
    benign  ours only         MULT MESH2                                 DY=0
    benign  ours only         MULT MESH2                                 I_LOWER=0
    benign  ours only         MULT MESH2                                 I_UPPER=0
    benign  ours only         MULT MESH2                                 J_LOWER=0
    benign  ours only         MULT MESH2                                 J_UPPER=0
    benign  ours only         MULT MESH2                                 K_LOWER=0
    benign  ours only         MESH#3                                     ID=M3
    benign  ours only         MULT MESH3                                 DY=0
    benign  ours only         MULT MESH3                                 I_LOWER=0
    benign  ours only         MULT MESH3                                 J_LOWER=0
    benign  ours only         MULT MESH3                                 J_UPPER=0
    benign  ours only         MULT MESH3                                 K_LOWER=0
    benign  ours only         TIME                                       T_BEGIN=0
    benign  ours only         MISC                                       GVEC=0,0,-9.81
    benign  ours only         MISC                                       HUMIDITY=40
    benign  ours only         MISC                                       TURBULENCE_MODEL=DEARDORFF
    benign  ours only         WIND                                       DIRECTION=270
    benign  ours only         WIND                                       Z_REF=10
    benign  ours only         VENT OPEN MB XMIN                          ID=OPEN_XMIN
    benign  ours only         VENT OPEN MB XMAX                          ID=OPEN_XMAX
    benign  ours only         VENT OPEN MB YMIN                          ID=OPEN_YMIN
    benign  ours only         VENT OPEN MB YMAX                          ID=OPEN_YMAX
    benign  ours only         VENT OPEN MB ZMAX                          ID=OPEN_ZMAX
    benign  ours only         PART TRACERS                               COLOR=BLUE
    benign  ours only         PART TRACERS                               DIAMETER=500
    benign  ours only         PART TRACERS                               DRAG_LAW=SPHERE
    benign  ours only         PART TRACERS                               N_STRATA=6
    benign  ours only         SURF TOP                                   BACKING=VOID
    benign  ours only         SURF TOP                                   GEOMETRY=CARTESIAN
    benign  ours only         OBST TOP XB -2,2,-2,2,0,75                 COLOR=GRAY
    benign  ours only         OBST TOP XB -2,2,-2,2,0,75                 ID=STACK
    benign  ours only         DEVC Z_CL                                  INITIAL_STATE=False
    benign  ours only         DEVC Z_CL                                  TRIP_DIRECTION=1
    benign  only in ours      DUMP                                       
    benign  only in ours      RADI                                       
