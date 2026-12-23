import ctypes
import os
import time


class Budget:
    def __init__(self):
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.psapi = ctypes.WinDLL("psapi", use_last_error=True)
        self.process = ctypes.c_void_p(-1)
        self.kernel.CreateJobObjectW.restype = ctypes.c_void_p
        self.job = ctypes.c_void_p(self.kernel.CreateJobObjectW(None, None))
        self.require(self.job.value)
        process_mask, system_mask = ctypes.c_size_t(), ctypes.c_size_t()
        self.require(self.kernel.GetProcessAffinityMask(self.process, ctypes.byref(process_mask), ctypes.byref(system_mask)))
        mask = process_mask.value
        affinity = 4 if mask & 4 else mask & -mask
        self.require(self.kernel.SetProcessAffinityMask(self.process, ctypes.c_size_t(affinity)))
        self.require(self.kernel.SetPriorityClass(self.process, 0x4000))
        limits = ctypes.create_string_buffer(144)
        ctypes.c_uint32.from_buffer(limits,16).value = 0x100
        ctypes.c_uint64.from_buffer(limits,112).value = 4096 * 1024**2
        self.require(self.kernel.SetInformationJobObject(self.job,9,limits,len(limits)))
        self.require(self.kernel.AssignProcessToJobObject(self.job,self.process))
        self.last = time.monotonic()
        self.cpu = time.process_time()
        self.sample = {}

    @staticmethod
    def require(success):
        if not success:
            raise ctypes.WinError(ctypes.get_last_error())

    def check(self, emit, force=False):
        now = time.monotonic()
        if not force and now-self.last < .5:
            return
        memory = (ctypes.c_uint64*8)()
        memory[0] = ctypes.sizeof(memory)
        self.require(self.kernel.GlobalMemoryStatusEx(memory))
        counters = ctypes.create_string_buffer(80)
        self.require(self.psapi.GetProcessMemoryInfo(self.process, counters, len(counters)))
        used = ctypes.c_uint64.from_buffer(counters,72).value
        cpu = time.process_time()
        self.sample = dict(free=memory[2]//1048576, private=used//1048576,
                           cpu=round(100*(cpu-self.cpu)/max(.01,now-self.last)/(os.cpu_count() or 1),1))
        self.cpu, self.last = cpu, now
        emit("aiResources", **self.sample)
        performance = (ctypes.c_uint64*13)()
        self.require(self.psapi.GetPerformanceInfo(performance,ctypes.sizeof(performance)))
        remaining = (performance[2]-performance[1])*performance[10]
        if memory[2] < 6*1024**3 or remaining < 8*1024**3 or used > 3500*1048576:
            raise ValueError("内存余量不足，已停止计算。请减少零件或关闭不需要的应用后再试")
