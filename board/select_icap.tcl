# Run only after a cold boot with the verified shell idle and no PCAP activity.
connect
targets -set -filter {name == "PSU"}
set previous [mrd -value 0xFFCA3008 1]
set wanted [expr {$previous & ~1}]
if {$previous != $wanted} {
    mwr 0xFFCA3008 $wanted
}
set actual [mrd -value 0xFFCA3008 1]
if {$actual != $wanted} {
    error "PCAP_CTRL readback mismatch: $actual"
}
puts "ICAP_SELECTED_OK PCAP_CTRL old=$previous new=$actual"
disconnect
