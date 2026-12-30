#include <napi/native_api.h>
#include <chrono>
#include <cstdint>
#include <dlfcn.h>
#include <string>
#include <unistd.h>
#include <memory>

namespace {
struct Job {
    napi_async_work work{};
    napi_deferred promise{};
    std::string plan, path, cache, build, error;
    int64_t timings[6]{};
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
    if(fn(j.path.c_str(),j.cache.c_str(),j.timings,msg,sizeof(msg)))j.error=msg;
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
        napi_create_array_with_length(env,6,&out);
        for(uint32_t i=0;i<6;i++){
            napi_value v;
            napi_create_int64(env,j->timings[i],&v);
            napi_set_element(env,out,i,v);
        }
        napi_resolve_deferred(env,j->promise,out);
    }
    napi_delete_async_work(env,j->work);
}
bool valid(const std::string& p) {
    if(p=="o2" || p=="o3" || p=="ir2" || p=="ir3") return true;
    return p.size()==3 && p[0]=='p' && p[1]>='0' && p[1]<='9'
        && p[2]>='0' && p[2]<='9' && p>="p01" && p<="p56";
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
