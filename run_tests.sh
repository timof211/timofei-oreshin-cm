python3 src/uvm.py assemble examples/spec_test.json tmp/spec.bin --test
echo *------------------------------------------*
python3 src/uvm.py assemble examples/copy_array.json tmp/copy.bin
python3 src/uvm.py run tmp/copy.bin tmp/copy.xml --range 4000:4120 --trace
grep -E 'address="(4100|4104|4108)"' tmp/copy.xml
echo *------------------------------------------*
python3 src/uvm.py assemble examples/ge_test.json tmp/ge.bin
python3 src/uvm.py run tmp/ge.bin tmp/ge.xml --range 6000:6020
grep -E 'address="(6008|6012)"' /tmp/ge.xml
echo *------------------------------------------*
for n in 1 2 3; do
  python3 src/uvm.py assemble examples/vector_ge_$n.json tmp/v$n.bin
  python3 src/uvm.py run tmp/v$n.bin tmp/v$n.xml --range 3000:3036
  echo "--- пример $n ---"
  grep -oP 'address="30(00|04|08|12|16|20|24|28|32)" value="\K\d+' tmp/v1.xml | paste -sd,
done
