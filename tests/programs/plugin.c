// The shared library that `loads` opens.
int plugged = 11;
int plugin_entry(int n) { return n + plugged; }
