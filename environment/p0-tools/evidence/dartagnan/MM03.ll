; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@result = internal global [4 x i32] zeroinitializer, align 16, !dbg !0
@.str = private unnamed_addr constant [33 x i8] c"result[0] != 1 || result[1] != 1\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@__PRETTY_FUNCTION__.main = private unnamed_addr constant [15 x i8] c"int main(void)\00", align 1, !dbg !28
@x = internal global i32 0, align 4, !dbg !34
@y = internal global i32 0, align 4, !dbg !39

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main() #0 !dbg !52 {
entry:
  %retval = alloca i32, align 4
  %threads = alloca [4 x i64], align 16
  store i32 0, ptr %retval, align 4
  call void @llvm.dbg.declare(metadata ptr %threads, metadata !56, metadata !DIExpression()), !dbg !61
  %arrayidx = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !62
  %call = call i32 @pthread_create(ptr noundef %arrayidx, ptr noundef null, ptr noundef @left, ptr noundef null) #5, !dbg !63
  %arrayidx1 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !64
  %call2 = call i32 @pthread_create(ptr noundef %arrayidx1, ptr noundef null, ptr noundef @right, ptr noundef null) #5, !dbg !65
  %arrayidx3 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 0, !dbg !66
  %0 = load i64, ptr %arrayidx3, align 16, !dbg !66
  %call4 = call i32 @pthread_join(i64 noundef %0, ptr noundef null), !dbg !67
  %arrayidx5 = getelementptr inbounds [4 x i64], ptr %threads, i64 0, i64 1, !dbg !68
  %1 = load i64, ptr %arrayidx5, align 8, !dbg !68
  %call6 = call i32 @pthread_join(i64 noundef %1, ptr noundef null), !dbg !69
  %2 = load i32, ptr @result, align 16, !dbg !70
  %cmp = icmp ne i32 %2, 1, !dbg !70
  br i1 %cmp, label %cond.true, label %lor.lhs.false, !dbg !70

lor.lhs.false:                                    ; preds = %entry
  %3 = load i32, ptr getelementptr inbounds ([4 x i32], ptr @result, i64 0, i64 1), align 4, !dbg !70
  %cmp7 = icmp ne i32 %3, 1, !dbg !70
  br i1 %cmp7, label %cond.true, label %cond.false, !dbg !70

cond.true:                                        ; preds = %lor.lhs.false, %entry
  br label %cond.end, !dbg !70

cond.false:                                       ; preds = %lor.lhs.false
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 184, ptr noundef @__PRETTY_FUNCTION__.main) #6, !dbg !70
  unreachable, !dbg !70

4:                                                ; No predecessors!
  br label %cond.end, !dbg !70

cond.end:                                         ; preds = %4, %cond.true
  ret i32 0, !dbg !71
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare void @llvm.dbg.declare(metadata, metadata, metadata) #1

; Function Attrs: nounwind
declare i32 @pthread_create(ptr noundef, ptr noundef, ptr noundef, ptr noundef) #2

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @left(ptr noundef %unused) #0 !dbg !72 {
entry:
  %unused.addr = alloca ptr, align 8
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !76, metadata !DIExpression()), !dbg !77
  %call = call i32 @exchange_pattern(ptr noundef @x, ptr noundef @y), !dbg !78
  store i32 %call, ptr @result, align 16, !dbg !79
  ret ptr null, !dbg !80
}

; Function Attrs: noinline nounwind optnone uwtable
define internal ptr @right(ptr noundef %unused) #0 !dbg !81 {
entry:
  %unused.addr = alloca ptr, align 8
  store ptr %unused, ptr %unused.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %unused.addr, metadata !82, metadata !DIExpression()), !dbg !83
  %call = call i32 @exchange_pattern(ptr noundef @y, ptr noundef @x), !dbg !84
  store i32 %call, ptr getelementptr inbounds ([4 x i32], ptr @result, i64 0, i64 1), align 4, !dbg !85
  ret ptr null, !dbg !86
}

declare i32 @pthread_join(i64 noundef, ptr noundef) #3

; Function Attrs: noreturn nounwind
declare void @__assert_fail(ptr noundef, ptr noundef, i32 noundef, ptr noundef) #4

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @exchange_pattern(ptr noundef %store, ptr noundef %load) #0 !dbg !87 {
entry:
  %store.addr = alloca ptr, align 8
  %load.addr = alloca ptr, align 8
  %value = alloca i32, align 4
  %atomic-temp = alloca i32, align 4
  %.atomictmp = alloca i32, align 4
  store ptr %store, ptr %store.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %store.addr, metadata !91, metadata !DIExpression()), !dbg !92
  store ptr %load, ptr %load.addr, align 8
  call void @llvm.dbg.declare(metadata ptr %load.addr, metadata !93, metadata !DIExpression()), !dbg !94
  call void @llvm.dbg.declare(metadata ptr %value, metadata !95, metadata !DIExpression()), !dbg !96
  %0 = load ptr, ptr %load.addr, align 8, !dbg !97
  %1 = load atomic i32, ptr %0 monotonic, align 4, !dbg !98
  store i32 %1, ptr %atomic-temp, align 4, !dbg !98
  %2 = load i32, ptr %atomic-temp, align 4, !dbg !98
  store i32 %2, ptr %value, align 4, !dbg !96
  %3 = load ptr, ptr %store.addr, align 8, !dbg !99
  store i32 1, ptr %.atomictmp, align 4, !dbg !100
  %4 = load i32, ptr %.atomictmp, align 4, !dbg !100
  store atomic i32 %4, ptr %3 monotonic, align 4, !dbg !100
  %5 = load i32, ptr %value, align 4, !dbg !101
  ret i32 %5, !dbg !102
}

attributes #0 = { noinline nounwind optnone uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nocallback nofree nosync nounwind speculatable willreturn memory(none) }
attributes #2 = { nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #4 = { noreturn nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #5 = { nounwind }
attributes #6 = { noreturn nounwind }

!llvm.dbg.cu = !{!2}
!llvm.module.flags = !{!44, !45, !46, !47, !48, !49, !50}
!llvm.ident = !{!51}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "result", scope: !2, file: !18, line: 12, type: !41, isLocal: true, isDefinition: true)
!2 = distinct !DICompileUnit(language: DW_LANG_C11, file: !3, producer: "Ubuntu clang version 18.1.3 (1ubuntu1)", isOptimized: false, runtimeVersion: 0, emissionKind: FullDebug, enums: !4, globals: !15, splitDebugInlining: false, nameTableKind: None)
!3 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "/tmp/weak-memory-p0-tools.KU9CQUIn/evidence-timed/dartagnan", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!4 = !{!5}
!5 = !DICompositeType(tag: DW_TAG_enumeration_type, name: "memory_order", file: !6, line: 65, baseType: !7, size: 32, elements: !8)
!6 = !DIFile(filename: "/usr/lib/llvm-18/lib/clang/18/include/stdatomic.h", directory: "", checksumkind: CSK_MD5, checksum: "1c2aee2a953dfc5407753d1f439b6977")
!7 = !DIBasicType(name: "unsigned int", size: 32, encoding: DW_ATE_unsigned)
!8 = !{!9, !10, !11, !12, !13, !14}
!9 = !DIEnumerator(name: "memory_order_relaxed", value: 0)
!10 = !DIEnumerator(name: "memory_order_consume", value: 1)
!11 = !DIEnumerator(name: "memory_order_acquire", value: 2)
!12 = !DIEnumerator(name: "memory_order_release", value: 3)
!13 = !DIEnumerator(name: "memory_order_acq_rel", value: 4)
!14 = !DIEnumerator(name: "memory_order_seq_cst", value: 5)
!15 = !{!16, !23, !28, !0, !34, !39}
!16 = !DIGlobalVariableExpression(var: !17, expr: !DIExpression())
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 184, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 264, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 33)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 184, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 184, type: !30, isLocal: true, isDefinition: true)
!30 = !DICompositeType(tag: DW_TAG_array_type, baseType: !31, size: 120, elements: !32)
!31 = !DIDerivedType(tag: DW_TAG_const_type, baseType: !20)
!32 = !{!33}
!33 = !DISubrange(count: 15)
!34 = !DIGlobalVariableExpression(var: !35, expr: !DIExpression())
!35 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !18, line: 10, type: !36, isLocal: true, isDefinition: true)
!36 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 101, baseType: !37)
!37 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !38)
!38 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!39 = !DIGlobalVariableExpression(var: !40, expr: !DIExpression())
!40 = distinct !DIGlobalVariable(name: "y", scope: !2, file: !18, line: 10, type: !36, isLocal: true, isDefinition: true)
!41 = !DICompositeType(tag: DW_TAG_array_type, baseType: !38, size: 128, elements: !42)
!42 = !{!43}
!43 = !DISubrange(count: 4)
!44 = !{i32 7, !"Dwarf Version", i32 5}
!45 = !{i32 2, !"Debug Info Version", i32 3}
!46 = !{i32 1, !"wchar_size", i32 4}
!47 = !{i32 8, !"PIC Level", i32 2}
!48 = !{i32 7, !"PIE Level", i32 2}
!49 = !{i32 7, !"uwtable", i32 2}
!50 = !{i32 7, !"frame-pointer", i32 2}
!51 = !{!"Ubuntu clang version 18.1.3 (1ubuntu1)"}
!52 = distinct !DISubprogram(name: "main", scope: !18, file: !18, line: 131, type: !53, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !55)
!53 = !DISubroutineType(types: !54)
!54 = !{!38}
!55 = !{}
!56 = !DILocalVariable(name: "threads", scope: !52, file: !18, line: 153, type: !57)
!57 = !DICompositeType(tag: DW_TAG_array_type, baseType: !58, size: 256, elements: !42)
!58 = !DIDerivedType(tag: DW_TAG_typedef, name: "pthread_t", file: !59, line: 27, baseType: !60)
!59 = !DIFile(filename: "/usr/include/x86_64-linux-gnu/bits/pthreadtypes.h", directory: "", checksumkind: CSK_MD5, checksum: "8a5acdbeec491eca11cf81cb1ef77ea7")
!60 = !DIBasicType(name: "unsigned long", size: 64, encoding: DW_ATE_unsigned)
!61 = !DILocation(line: 153, column: 15, scope: !52)
!62 = !DILocation(line: 155, column: 21, scope: !52)
!63 = !DILocation(line: 155, column: 5, scope: !52)
!64 = !DILocation(line: 156, column: 21, scope: !52)
!65 = !DILocation(line: 156, column: 5, scope: !52)
!66 = !DILocation(line: 170, column: 18, scope: !52)
!67 = !DILocation(line: 170, column: 5, scope: !52)
!68 = !DILocation(line: 171, column: 18, scope: !52)
!69 = !DILocation(line: 171, column: 5, scope: !52)
!70 = !DILocation(line: 184, column: 5, scope: !52)
!71 = !DILocation(line: 189, column: 5, scope: !52)
!72 = distinct !DISubprogram(name: "left", scope: !18, file: !18, line: 99, type: !73, scopeLine: 99, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!73 = !DISubroutineType(types: !74)
!74 = !{!75, !75}
!75 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: null, size: 64)
!76 = !DILocalVariable(name: "unused", arg: 1, scope: !72, file: !18, line: 99, type: !75)
!77 = !DILocation(line: 99, column: 25, scope: !72)
!78 = !DILocation(line: 100, column: 17, scope: !72)
!79 = !DILocation(line: 100, column: 15, scope: !72)
!80 = !DILocation(line: 101, column: 5, scope: !72)
!81 = distinct !DISubprogram(name: "right", scope: !18, file: !18, line: 103, type: !73, scopeLine: 103, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!82 = !DILocalVariable(name: "unused", arg: 1, scope: !81, file: !18, line: 103, type: !75)
!83 = !DILocation(line: 103, column: 26, scope: !81)
!84 = !DILocation(line: 104, column: 17, scope: !81)
!85 = !DILocation(line: 104, column: 15, scope: !81)
!86 = !DILocation(line: 105, column: 5, scope: !81)
!87 = distinct !DISubprogram(name: "exchange_pattern", scope: !18, file: !18, line: 86, type: !88, scopeLine: 86, flags: DIFlagPrototyped, spFlags: DISPFlagLocalToUnit | DISPFlagDefinition, unit: !2, retainedNodes: !55)
!88 = !DISubroutineType(types: !89)
!89 = !{!38, !90, !90}
!90 = !DIDerivedType(tag: DW_TAG_pointer_type, baseType: !36, size: 64)
!91 = !DILocalVariable(name: "store", arg: 1, scope: !87, file: !18, line: 86, type: !90)
!92 = !DILocation(line: 86, column: 41, scope: !87)
!93 = !DILocalVariable(name: "load", arg: 2, scope: !87, file: !18, line: 86, type: !90)
!94 = !DILocation(line: 86, column: 60, scope: !87)
!95 = !DILocalVariable(name: "value", scope: !87, file: !18, line: 88, type: !38)
!96 = !DILocation(line: 88, column: 9, scope: !87)
!97 = !DILocation(line: 88, column: 38, scope: !87)
!98 = !DILocation(line: 88, column: 17, scope: !87)
!99 = !DILocation(line: 89, column: 27, scope: !87)
!100 = !DILocation(line: 89, column: 5, scope: !87)
!101 = !DILocation(line: 90, column: 12, scope: !87)
!102 = !DILocation(line: 90, column: 5, scope: !87)
