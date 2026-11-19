# Run in a flat scratch directory containing dfxisp_accel.cpp and its headers.
foreach top {rm_normal_tone_top rm_low_light_tone_top} {
    open_project -reset hls_$top
    set_top $top
    add_files dfxisp_accel.cpp -cflags "-std=c++17 -I[file normalize .]"
    open_solution -reset solution1
    set_part xczu7ev-ffvc1156-2-e
    create_clock -period 5.0 -name default
    csynth_design
    export_design -format ip_catalog
    close_project
}
exit
