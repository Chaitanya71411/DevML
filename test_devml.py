"""
Test script to validate DevML basic functionality
"""

import devml
import time
import random


def test_basic_tracking():
    """Test basic experiment tracking"""
    print("Testing basic tracking...")


    tracker = devml.init(project_name="test_project", experiment_name="my_first_test")


    for step in range(5):

        loss = 1.0 - (step * 0.15) + random.uniform(-0.05, 0.05)
        accuracy = step * 0.18 + random.uniform(-0.02, 0.02)

        devml.log({
            "loss": loss,
            "accuracy": accuracy,
        }, step=step)

        time.sleep(0.5)  # So you can see the progress

    # Finish experiment
    devml.finish()
    print(" Basic tracking test completed!")


if __name__ == "__main__":
    test_basic_tracking()
    print("\n Test completed! Your DevML is working!")