#include <napi/native_api.h>
#include <chrono>
#include <cstdint>
#include <dlfcn.h>
#include <string>
#include <unistd.h>
#include <memory>

#include <atomic>
#include <ctime>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <pthread.h>
#include <vector>
namespace {
using Ns = int64_t;
static Ns tick(clockid_t id) {
    timespec t{};
    if(clock_gettime(id,&t)!=0) return -1;
    return Ns(t.tv_sec)*1000000000LL+t.tv_nsec;
}
static Ns bootMs() {
#ifdef CLOCK_BOOTTIME
    Ns n=tick(CLOCK_BOOTTIME);
    if(n>=0)return n/1000000;
#endif
    FILE *f=fopen("/proc/uptime","r");
    double s=0; if(!f)return -1;
    int ok=fscanf(f,"%lf",&s);fclose(f);
    return ok==1?Ns(s*1000):-1;
}
static int readInt(const std::string& file) {
    char b[48]{};
    int fd=open(file.c_str(),O_RDONLY|O_CLOEXEC);
    if(fd<0)return -1;
    ssize_t got=read(fd,b,sizeof(b)-1);close(fd);
    if(got<1)return -1;
    long v=strtol(b,nullptr,10);
    return v>0 && v<20000000 ? int(v) : -1;
}
static int processor(int fd,int *tid=nullptr) {
    char buf[2048]{};
    if(fd<0 || pread(fd,buf,sizeof(buf)-1,0)<1)return -1;
    if(tid && atoi(buf)>0) *tid=atoi(buf);
    char *p=strrchr(buf,')');
    if(!p)return -1;
    ++p;
    for(int f=3;f<=39;++f){
        while(*p==' ')++p;
        if(*p=='\0')return -1;
        if(f==39) {
            char *end=nullptr;
            long k=strtol(p,&end,10);
            return end!=p && k>=0 && k<=4095?int(k):-1;
        }
        while(*p && *p!=' ')++p;
    }
    return -1;
}
using GetInt=int(*)();
struct Sample {Ns ms;int cpu,khz,kind;};
static Sample point(int cpu,Ns ms) {
    Sample s{ms,cpu,-1,0};
    if(cpu<0)return s;
    auto base=std::string("/sys/devices/system/cpu/cpu")+std::to_string(cpu)+"/cpufreq/";
    s.khz=readInt(base+"cpuinfo_cur_freq");
    if(s.khz>0)s.kind=1;
    else {s.khz=readInt(base+"scaling_cur_freq");if(s.khz>0)s.kind=2;}
    return s;
}
struct Trace {
    int tid=-1,fd=-1,created=-1;
    GetInt core=nullptr;
    Ns begin=0,boot=-1,startCpu=-1,wall=-1,cpuTime=-1;
    Sample before{},after{};
    std::atomic<bool> done{false};
    pthread_t thread{};
    std::vector<Sample> data;
    static void* watch(void *arg) {
        auto& a=*static_cast<Trace*>(arg);
        for(int i=0;i<48;++i) {
            timespec dt{0,40000000L};
            nanosleep(&dt,nullptr);
            if(a.done.load())break;
            int c=processor(a.fd);
            if(a.done.load())break;
            a.data.push_back(point(c,(tick(CLOCK_MONOTONIC)-a.begin)/1000000));
        }
        return nullptr;
    }
    int here() {
        int c=core?core():-1;
        return c>=0?c:processor(fd);
    }
    void start() {
        core=reinterpret_cast<GetInt>(dlsym(RTLD_DEFAULT,"sched_getcpu"));
        auto id=reinterpret_cast<GetInt>(dlsym(RTLD_DEFAULT,"gettid"));
        if(id)tid=id();
        // Resolve thread-self on the actual SQLite worker before creating an observer.
        fd=open("/proc/thread-self/stat",O_RDONLY|O_CLOEXEC);
        if(fd<0 && tid>0) {
            auto path=std::string("/proc/self/task/")+std::to_string(tid)+"/stat";
            fd=open(path.c_str(),O_RDONLY|O_CLOEXEC);
        }
        processor(fd,&tid);
        before=point(here(),0);
        data.reserve(48);
        boot=bootMs();
        begin=tick(CLOCK_MONOTONIC);
        if(fd>=0)created=pthread_create(&thread,nullptr,watch,this);
        startCpu=tick(CLOCK_THREAD_CPUTIME_ID);
    }
    void finish() {
        Ns endCpu=tick(CLOCK_THREAD_CPUTIME_ID);
        wall=tick(CLOCK_MONOTONIC)-begin;
        done.store(true);
        after=point(here(),wall/1000000);
        if(startCpu>=0 && endCpu>=startCpu)cpuTime=endCpu-startCpu;
        if(created==0)pthread_join(thread,nullptr);
        if(fd>=0)close(fd);
    }
    void append(std::vector<Ns>& v) {
        v.insert(v.end(),{tid,boot,wall,cpuTime,created});
        auto put=[&](Sample s){v.insert(v.end(),{s.ms,s.cpu,s.khz,s.kind});};
        put(before);
        for(auto s:data)if(s.ms<=after.ms)put(s);
        put(after);
    }
};
}

namespace {
struct Job {
    napi_async_work work{};
    napi_deferred promise{};
    std::string plan, path, cache, build, error;
    int64_t timings[6]{};
    Trace trace;
};
bool readString(napi_env env, napi_value arg, std::string& s) {
    size_t n=0, got=0;
    if(napi_get_value_string_utf8(env,arg,nullptr,0,&n)!=napi_ok||n==0||n>4096)return false;
    s.resize(n+1);
    if(napi_get_value_string_utf8(env,arg,s.data(),n+1,&got)!=napi_ok||got!=n)return false;
    s.resize(n);
    return s.find('\0')==std::string::npos;
}
void execute(napi_env,void* opaque) {
    auto& j=*static_cast<Job*>(opaque);
    std::string name="libsql95_"+j.plan+".so";
    auto t=std::chrono::steady_clock::now();
    void *h=dlopen(name.c_str(),RTLD_NOW|RTLD_LOCAL);
    j.timings[4]=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-t).count();
    j.timings[5]=getpid();
    if(!h){const char *e=dlerror();j.error=e?e:"dlopen failed";return;}
    using Id=const char*(*)();
    using Run=int(*)(const char*,const char*,int64_t*,char*,size_t);
    auto id=reinterpret_cast<Id>(dlsym(h,"sqlite94_id"));
    auto fn=reinterpret_cast<Run>(dlsym(h,"sqlite94_run"));
    if(!id||!fn){j.error="Missing SQLite bench exports";return;}
    std::string upper=j.plan;
    for(char& c:upper) if(c>='a' && c<='z') c=char(c-'a'+'A');
    if(j.build+"_"+upper!=id()){j.error="Stale or incorrect .so, rebuild entry";return;}
    char msg[256]={};
    j.trace.start();
    if(fn(j.path.c_str(),j.cache.c_str(),j.timings,msg,sizeof(msg)))j.error=msg;
    j.trace.finish();
    // Keep this single library resident until the application process exits.
}
void complete(napi_env env,napi_status status,void* data) {
    std::unique_ptr<Job> j(static_cast<Job*>(data));
    napi_value out=nullptr;
    if(status!=napi_ok || !j->error.empty()){
        napi_value msg=nullptr;
        napi_create_string_utf8(env,j->error.empty()?"Worker cancelled":j->error.c_str(),NAPI_AUTO_LENGTH,&msg);
        napi_create_error(env,nullptr,msg,&out);
        napi_reject_deferred(env,j->promise,out);
    }else{
        std::vector<Ns> v(j->timings,j->timings+6);
        j->trace.append(v);
        napi_create_array_with_length(env,v.size(),&out);
        for(uint32_t i=0;i<v.size();i++){
            napi_value item;
            napi_create_int64(env,v[i],&item);
            napi_set_element(env,out,i,item);
        }
        napi_resolve_deferred(env,j->promise,out);
    }
    napi_delete_async_work(env,j->work);
}
bool valid(const std::string& p) {
    return p=="o2" || p=="o3" || p=="p15" || p=="p21" || p=="p23" || p=="p26";
}
napi_value start(napi_env env,napi_callback_info info) {
    size_t n=4;
    napi_value args[4],promise,label;
    auto j=std::make_unique<Job>();
    static bool used=false;
    if(used || napi_get_cb_info(env,info,&n,args,nullptr,nullptr)!=napi_ok || n!=4 ||
        !readString(env,args[0],j->plan)||!readString(env,args[1],j->path)||
        !readString(env,args[2],j->cache)||!readString(env,args[3],j->build)||
        !valid(j->plan)){
        napi_throw_error(env,nullptr,"Invalid request or app already used");return nullptr;
    }
    if(napi_create_promise(env,&j->promise,&promise)!=napi_ok||
       napi_create_string_utf8(env,"Sql95",NAPI_AUTO_LENGTH,&label)!=napi_ok||
       napi_create_async_work(env,nullptr,label,execute,complete,j.get(),&j->work)!=napi_ok||
       napi_queue_async_work(env,j->work)!=napi_ok){
        if(j->work)napi_delete_async_work(env,j->work);
        napi_throw_error(env,nullptr,"Cannot schedule SQLite worker");return nullptr;
    }
    j.release();used=true;return promise;
}
napi_value init(napi_env env,napi_value exports) {
    napi_property_descriptor desc[]={{"runBench",nullptr,start,nullptr,nullptr,nullptr,napi_default,nullptr}};
    napi_define_properties(env,exports,1,desc);
    return exports;
}
napi_module mod={1,0,nullptr,init,"entry",nullptr,{0}};
}
extern "C" __attribute__((constructor)) void RegisterEntryModule(){napi_module_register(&mod);}
