import time
import numpy as np
import jetFunctions as j

count = 50
stepsBetween = 15
samples = 10
filename = "test_80mm_ходит.txt"

try:
    j.initSpiAdc()
    j.initStepMotorGpio()


    raws = []

    for i in range(count):
        values = []
        for k in range(samples):
            values.append(j.getAdc())
            time.sleep(0.05)

        raws.append((i * stepsBetween, np.median(values)))

        j.stepForward(stepsBetween)
        time.sleep(0.2)
    
    j.stepBackward(count*stepsBetween)
    np.savetxt(filename, np.array(raws), fmt =["%d", "%.1f"], header="step adc")

    print("все")

finally:
    j.deinitSpiAdc()
    j.deinitStepMotorGpio()
