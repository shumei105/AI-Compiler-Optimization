// Identical harness object for all variants. One call per process.
#include "sqlite3.h"
#include "oracle.h"
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
static int64_t ns(void) {
  struct timespec t;
  if(clock_gettime(CLOCK_MONOTONIC,&t)) return -1;
  return (int64_t)t.tv_sec*1000000000+t.tv_nsec;
}
__attribute__((visibility("default")))
int sqlite94_run(const char *path,const char *cache,int64_t *timing,char *msg,size_t cap) {
  sqlite3 *db=0;
  sqlite3_stmt *s=0;
  int rc=0, i=0, rows[4]={0}, cols[4]={0}, count=0;
  long long got[4*64*4];
  if(strcmp(sqlite3_libversion(),"3.50.4")) {snprintf(msg,cap,"Wrong SQLite");return 1;}
  sqlite3_temp_directory=sqlite3_mprintf("%s",cache);
  if(!sqlite3_temp_directory){snprintf(msg,cap,"No temp path");return 2;}
  int64_t start=ns();
  rc=sqlite3_open_v2(path,&db,SQLITE_OPEN_READONLY,NULL);
  if(rc!=SQLITE_OK)goto error;
  for(i=0;i<4;i++){
    int64_t t=i==0?start:ns();
    rc=sqlite3_prepare_v2(db,queries[i],-1,&s,NULL);
    if(rc!=SQLITE_OK)goto error;
    cols[i]=sqlite3_column_count(s);
    if(cols[i]>4)goto mismatch;
    while((rc=sqlite3_step(s))==SQLITE_ROW){
      if(rows[i]>=64)goto mismatch;
      for(int j=0;j<cols[i];j++){
        if(sqlite3_column_type(s,j)!=SQLITE_INTEGER)goto mismatch;
        got[count++]=sqlite3_column_int64(s,j);
      }
      rows[i]++;
    }
    if(rc!=SQLITE_DONE)goto error;
    rc=sqlite3_finalize(s);s=NULL;
    timing[i]=ns()-t;
    if(rc!=SQLITE_OK || t<0 || timing[i]<=0)goto error;
  }
  rc=sqlite3_close(db);
  if(rc!=SQLITE_OK)goto error;
  db=NULL;
  for(i=0;i<4;i++)if(rows[i]!=nr[i]||cols[i]!=nc[i])goto mismatch;
  if((size_t)count!=sizeof(expected)/sizeof(expected[0])||memcmp(got,expected,sizeof(expected)))goto mismatch;
  return 0;
mismatch:
  snprintf(msg,cap,"Reference mismatch (stage %d, 4=values)",i);goto cleanup;
error:
  snprintf(msg,cap,"SQL stage %d rc %d %.140s",i,rc,db?sqlite3_errmsg(db):"open");
cleanup:
  if(s)sqlite3_finalize(s);
  if(db)sqlite3_close(db);
  return 3;
}
