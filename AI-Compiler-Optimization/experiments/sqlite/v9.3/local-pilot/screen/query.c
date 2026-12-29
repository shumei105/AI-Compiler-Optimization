
    #include "sqlite3.h"
    #include <stdio.h>
    #include <stdlib.h>
    #include <stdint.h>
    #include <time.h>
    #include <string.h>
    static sqlite3 *db;
    static long long ns(void){
        struct timespec t; if(clock_gettime(CLOCK_MONOTONIC,&t)) exit(8);
        return (long long)t.tv_sec*1000000000LL+t.tv_nsec;
    }
    static void check(int rc){
        if(rc!=SQLITE_OK){fprintf(stderr,"SQLite %d %s\n",rc,sqlite3_errmsg(db));exit(2);}
    }
    static const char *sql[]={"SELECT product,uid,kind,cents FROM events ORDER BY rowid LIMIT 1",
"SELECT count(*),coalesce(sum(cents),0) FROM events INDEXED BY by_product WHERE product IN (3762,3763,3774,3776,3806,3865,3928,3929,3936,3945,3959,4006,4076,4104,4119,4131,4184,4185,4200,4203,4210,4216,4229,4270,4382,4409,4431,4476,4497,4528,4547,4549,4552,4554,4560,4565,4571,4572,4575,4579,4581,4586,4587,4591,4599,4600,4602,4604,4607,4609,4612,4619,4620,4621,4631,4632,4637,4639,4643,4645,4646,4648,4649,4650,4654,4662,4664,4665,4666,4667,4668,4670,4672,4675,4680,4683,4685,4689,4698,4705,4708,4713,4737,4743,4750,4751,4753,4754,4758,4764,4765,4766,4768,4781,4782,4783,4785,4788,4793,4796,4807,4808,4809,4810,4817,4820,4831,4833,4841,4851,4852,4853,4854,4865,4866,4870,4879,4894,4895,4901,4902,4903,4905,4914,4915,4922,4923,4931,4936,4938,4940,4942,4950,4958,4959,4961,4962,4964,4965,4967,4969,4972,4973,4975,4977,4986,4996,4997,5001,5006,5007,5013,5020,5022,5023,5024,5027,5028,5031,5032,5037,5041,5057,5067,5076,5123,5143,5148,5157,5166,5170,5212,5228,5240,5261,5265,5275,5276,5288,5292,5302,5304,5305,5308,5310,5312,5321,5322,5335,5337,5339,5340,5342,5343,5345,5348,5359,5367,5370,5371,5372,5374,5375,5378,5379,5381,5385,5393,5394,5395,5405,5408,5412,5413,5415,5426,5461,5463,5464,5465,5466,5467,5480,5489,5506,5507,5525,5526,5527,5528,5529,5530,5531,5532,5533,5534,5535,5539,5540,5542,5546,5547,5551,5552,5572,5580,5581,5584,5585,5587,5588,5589,5689,5912,5916,5918)",
"SELECT uid,count(*),sum(cents) FROM events GROUP BY uid ORDER BY 2 DESC,3 DESC,1 LIMIT 50",
"SELECT e.kind,count(*),sum(e.cents-p.avg_cents) FROM events e JOIN products p ON p.product=e.product GROUP BY e.kind ORDER BY e.kind"};
    int main(int argc,char**argv){
        if(argc!=2 || strcmp(sqlite3_libversion(),"3.50.4")) return 3;
        long long res[4][64][4],elapsed[4]; int rows[4]={0},cols[4]={0};
        long long start=ns();
        check(sqlite3_open_v2(argv[1],&db,SQLITE_OPEN_READONLY,NULL));
        for(int i=0;i<4;i++){
            long long before=(i==0?start:ns());
            sqlite3_stmt *s=0;
            check(sqlite3_prepare_v2(db,sql[i],-1,&s,NULL));
            cols[i]=sqlite3_column_count(s); if(cols[i]>4) return 4;
            int rc;
            while((rc=sqlite3_step(s))==SQLITE_ROW){
                if(rows[i]>=64) return 5;
                for(int j=0;j<cols[i];j++){
                    if(sqlite3_column_type(s,j)!=SQLITE_INTEGER) return 6;
                    res[i][rows[i]][j]=(long long)sqlite3_column_int64(s,j);
                }
                rows[i]++;
            }
            if(rc!=SQLITE_DONE) check(rc);
            check(sqlite3_finalize(s));elapsed[i]=ns()-before;
        }
        check(sqlite3_close(db));
        for(int i=0;i<4;i++){
            printf("%lld [",elapsed[i]);
            for(int a=0;a<rows[i];a++){
                printf("%s[",a?",":"");
                for(int b=0;b<cols[i];b++) printf("%s%lld",b?",":"",res[i][a][b]);
                printf("]");
            }
            puts("]");
        }
        return 0;
    }
    