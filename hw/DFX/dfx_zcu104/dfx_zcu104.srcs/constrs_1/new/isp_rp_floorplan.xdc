create_pblock pblock_isp_rp
add_cells_to_pblock [get_pblocks pblock_isp_rp] [get_cells -quiet [list NormalISP_zcu104_design1_i/isp_rp]]
resize_pblock [get_pblocks pblock_isp_rp] -add {CLOCKREGION_X1Y0:CLOCKREGION_X2Y0}
set_property SNAPPING_MODE ON [get_pblocks pblock_isp_rp]
