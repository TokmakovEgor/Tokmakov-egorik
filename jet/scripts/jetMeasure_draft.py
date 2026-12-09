import jetFunctions as j
import time
import acp
j.initSpiAdc()
print(j.getAdc())


clas = None
count = 60
stepsBetween = 28
samples = 10
fact_dots = []
j.initStepMotorGpio()
try:
    for i in range(count):
        data = []
        for p in range(samples):
            data.append(j.getAdc(get_number))
        fact_dots.append(sum(data)/samples)
        #j.stepForward(stepsBetween)
        time.sleep(0.2)
    #j.stepBackward(count*stepsBetween)

    clas = acp.MCP3021(5, verbose = False)


    print(fact_dots)


finally:
    if clas is not None:
        clas.deinit()
    j.deinitSpiAdc()
    j.deinitStepMotorGpio()

