import os
import sys
import glob
import matplotlib
matplotlib.use('Agg') # Set headless backend so no windows pop up
import matplotlib.pyplot as plt
plt.show = lambda: None # Suppress blocking show()

import visualizer

def main():
    output_dir = r"C:\Users\Terry\source\repos\ICCAD_E\output"
    cfg_files = glob.glob(os.path.join(output_dir, "*.cfg"))
    
    for cfg_path in sorted(cfg_files):
        print(f"Redrawing layout for: {cfg_path}")
        # Reset args
        sys.argv = ["visualizer.py", cfg_path]
        try:
            visualizer.main()
        except Exception as e:
            print(f"Failed to redraw {cfg_path}: {e}")

if __name__ == "__main__":
    main()
