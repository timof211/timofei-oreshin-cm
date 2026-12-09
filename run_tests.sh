python src/uvm.py assemble examples/spec_test.json /tmp/spec.bin --test
echo *-----------------------------*
python src/uvm.py assemble examples/copy_array.json /tmp/copy.bin
python src/uvm.py run /tmp/copy.bin /tmp/copy.xml --range 4000:4120
echo *-----------------------------*
python src/uvm.py assemble examples/ge_test.json /tmp/ge.bin
python src/uvm.py run /tmp/ge.bin /tmp/ge.xml --range 6000:6020
echo *-----------------------------*
for n in 1 2 3; do
  python src/uvm.py assemble examples/vector_ge_$n.json /tmp/v$n.bin
  python src/uvm.py run /tmp/v$n.bin /tmp/v$n.xml --range 3000:3036
done