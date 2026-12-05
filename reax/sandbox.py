"""Restrict a loaded Linux analysis worker before it reads artifact bytes."""
import ctypes
import errno


def isolate():
    lib = ctypes.CDLL("libseccomp.so.2")
    lib.seccomp_init.argtypes = [ctypes.c_uint32]
    lib.seccomp_init.restype = ctypes.c_void_p
    lib.seccomp_release.argtypes = [ctypes.c_void_p]
    lib.seccomp_load.argtypes = [ctypes.c_void_p]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    # The default disposition applies to file opening, networking and process creation.
    context = lib.seccomp_init(0x00050000 | errno.EPERM)
    if not context:
        raise RuntimeError("Could not initialize the static-analysis sandbox")
    allowed = (
        "read", "write", "close", "fstat", "fstat64", "lseek", "_llseek",
        "brk", "mmap", "mmap2", "mprotect", "munmap", "mremap", "madvise",
        "rt_sigaction", "rt_sigprocmask", "rt_sigreturn", "sigaltstack",
        "futex", "futex_time64", "clock_gettime", "clock_gettime64", "getrandom",
        "exit", "exit_group",
    )
    try:
        for name in allowed:
            number = lib.seccomp_syscall_resolve_name(name.encode("ascii"))
            if number >= 0 and lib.seccomp_rule_add(context, 0x7FFF0000, number, 0) < 0:
                raise RuntimeError(f"Could not configure sandbox syscall {name}")
        # libseccomp sets no_new_privs by default before installing this filter.
        if lib.seccomp_load(context) < 0:
            raise RuntimeError("Could not load the static-analysis sandbox")
    finally:
        lib.seccomp_release(context)
