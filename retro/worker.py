"""Private worker entrypoint; never use with arbitrary arguments."""
import sys
if sys.platform.startswith("linux"):
    import resource
    cap=1536*1024*1024
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
from optimizer import optimize, MAX_BYTES

def main():
    data=sys.stdin.buffer.read(MAX_BYTES+1)
    if not data or len(data)>MAX_BYTES:
        raise ValueError("input size")
    result=optimize(data,sys.argv[1],sys.argv[2]=="1")
    sys.stdout.buffer.write((result.status+" "+result.reason+"\n").encode("ascii"))
    sys.stdout.buffer.write(result.data)

if __name__=="__main__":
    main()
