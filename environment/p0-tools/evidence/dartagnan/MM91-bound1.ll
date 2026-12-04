; ModuleID = '/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c'
source_filename = "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c"
target datalayout = "e-m:e-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-linux-gnu"

@x = internal global i32 0, align 4, !dbg !0
@.str = private unnamed_addr constant [56 x i8] c"atomic_load_explicit(&x, memory_order_relaxed) == limit\00", align 1, !dbg !16
@.str.1 = private unnamed_addr constant [86 x i8] c"/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c\00", align 1, !dbg !23
@__PRETTY_FUNCTION__.main = private unnamed_addr constant [15 x i8] c"int main(void)\00", align 1, !dbg !28

; Function Attrs: noinline nounwind optnone uwtable
define dso_local i32 @main() #0 !dbg !45 {
entry:
  %retval = alloca i32, align 4
  %limit = alloca i32, align 4
  %i = alloca i32, align 4
  %.atomictmp = alloca i32, align 4
  %atomic-temp = alloca i32, align 4
  %atomic-temp3 = alloca i32, align 4
  store i32 0, ptr %retval, align 4
  call void @llvm.dbg.declare(metadata ptr %limit, metadata !49, metadata !DIExpression()), !dbg !50
  %call = call i32 @__VERIFIER_nondet_int(), !dbg !51
  store i32 %call, ptr %limit, align 4, !dbg !50
  %0 = load i32, ptr %limit, align 4, !dbg !52
  %cmp = icmp slt i32 %0, 0, !dbg !54
  br i1 %cmp, label %if.then, label %lor.lhs.false, !dbg !55

lor.lhs.false:                                    ; preds = %entry
  %1 = load i32, ptr %limit, align 4, !dbg !56
  %cmp1 = icmp sgt i32 %1, 3, !dbg !57
  br i1 %cmp1, label %if.then, label %if.end, !dbg !58

if.then:                                          ; preds = %lor.lhs.false, %entry
  store i32 0, ptr %retval, align 4, !dbg !59
  br label %return, !dbg !59

if.end:                                           ; preds = %lor.lhs.false
  call void @llvm.dbg.declare(metadata ptr %i, metadata !61, metadata !DIExpression()), !dbg !63
  store i32 0, ptr %i, align 4, !dbg !63
  br label %for.cond, !dbg !64

for.cond:                                         ; preds = %for.inc, %if.end
  %2 = load i32, ptr %i, align 4, !dbg !65
  %3 = load i32, ptr %limit, align 4, !dbg !67
  %cmp2 = icmp slt i32 %2, %3, !dbg !68
  br i1 %cmp2, label %for.body, label %for.end, !dbg !69

for.body:                                         ; preds = %for.cond
  store i32 1, ptr %.atomictmp, align 4, !dbg !70
  %4 = load i32, ptr %.atomictmp, align 4, !dbg !70
  %5 = atomicrmw add ptr @x, i32 %4 monotonic, align 4, !dbg !70
  store i32 %5, ptr %atomic-temp, align 4, !dbg !70
  %6 = load i32, ptr %atomic-temp, align 4, !dbg !70
  br label %for.inc, !dbg !72

for.inc:                                          ; preds = %for.body
  %7 = load i32, ptr %i, align 4, !dbg !73
  %inc = add nsw i32 %7, 1, !dbg !73
  store i32 %inc, ptr %i, align 4, !dbg !73
  br label %for.cond, !dbg !74, !llvm.loop !75

for.end:                                          ; preds = %for.cond
  %8 = load atomic i32, ptr @x monotonic, align 4, !dbg !78
  store i32 %8, ptr %atomic-temp3, align 4, !dbg !78
  %9 = load i32, ptr %atomic-temp3, align 4, !dbg !78
  %10 = load i32, ptr %limit, align 4, !dbg !78
  %cmp4 = icmp eq i32 %9, %10, !dbg !78
  br i1 %cmp4, label %cond.true, label %cond.false, !dbg !78

cond.true:                                        ; preds = %for.end
  br label %cond.end, !dbg !78

cond.false:                                       ; preds = %for.end
  call void @__assert_fail(ptr noundef @.str, ptr noundef @.str.1, i32 noundef 151, ptr noundef @__PRETTY_FUNCTION__.main) #4, !dbg !78
  unreachable, !dbg !78

11:                                               ; No predecessors!
  br label %cond.end, !dbg !78

cond.end:                                         ; preds = %11, %cond.true
  store i32 0, ptr %retval, align 4, !dbg !79
  br label %return, !dbg !79

return:                                           ; preds = %cond.end, %if.then
  %12 = load i32, ptr %retval, align 4, !dbg !80
  ret i32 %12, !dbg !80
}

; Function Attrs: nocallback nofree nosync nounwind speculatable willreturn memory(none)
declare void @llvm.dbg.declare(metadata, metadata, metadata) #1

declare i32 @__VERIFIER_nondet_int() #2

; Function Attrs: noreturn nounwind
declare void @__assert_fail(ptr noundef, ptr noundef, i32 noundef, ptr noundef) #3

attributes #0 = { noinline nounwind optnone uwtable "frame-pointer"="all" "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { nocallback nofree nosync nounwind speculatable willreturn memory(none) }
attributes #2 = { "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { noreturn nounwind "frame-pointer"="all" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #4 = { noreturn nounwind }

!llvm.dbg.cu = !{!2}
!llvm.module.flags = !{!37, !38, !39, !40, !41, !42, !43}
!llvm.ident = !{!44}

!0 = !DIGlobalVariableExpression(var: !1, expr: !DIExpression())
!1 = distinct !DIGlobalVariable(name: "x", scope: !2, file: !18, line: 10, type: !34, isLocal: true, isDefinition: true)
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
!15 = !{!16, !23, !28, !0}
!16 = !DIGlobalVariableExpression(var: !17, expr: !DIExpression())
!17 = distinct !DIGlobalVariable(scope: null, file: !18, line: 151, type: !19, isLocal: true, isDefinition: true)
!18 = !DIFile(filename: "/home/ytakano/program/weak_memory_verification/benchmark/public/memory-model/litmus.c", directory: "", checksumkind: CSK_MD5, checksum: "20bffeb2c89667772118cf6f1e19d177")
!19 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 448, elements: !21)
!20 = !DIBasicType(name: "char", size: 8, encoding: DW_ATE_signed_char)
!21 = !{!22}
!22 = !DISubrange(count: 56)
!23 = !DIGlobalVariableExpression(var: !24, expr: !DIExpression())
!24 = distinct !DIGlobalVariable(scope: null, file: !18, line: 151, type: !25, isLocal: true, isDefinition: true)
!25 = !DICompositeType(tag: DW_TAG_array_type, baseType: !20, size: 688, elements: !26)
!26 = !{!27}
!27 = !DISubrange(count: 86)
!28 = !DIGlobalVariableExpression(var: !29, expr: !DIExpression())
!29 = distinct !DIGlobalVariable(scope: null, file: !18, line: 151, type: !30, isLocal: true, isDefinition: true)
!30 = !DICompositeType(tag: DW_TAG_array_type, baseType: !31, size: 120, elements: !32)
!31 = !DIDerivedType(tag: DW_TAG_const_type, baseType: !20)
!32 = !{!33}
!33 = !DISubrange(count: 15)
!34 = !DIDerivedType(tag: DW_TAG_typedef, name: "atomic_int", file: !6, line: 101, baseType: !35)
!35 = !DIDerivedType(tag: DW_TAG_atomic_type, baseType: !36)
!36 = !DIBasicType(name: "int", size: 32, encoding: DW_ATE_signed)
!37 = !{i32 7, !"Dwarf Version", i32 5}
!38 = !{i32 2, !"Debug Info Version", i32 3}
!39 = !{i32 1, !"wchar_size", i32 4}
!40 = !{i32 8, !"PIC Level", i32 2}
!41 = !{i32 7, !"PIE Level", i32 2}
!42 = !{i32 7, !"uwtable", i32 2}
!43 = !{i32 7, !"frame-pointer", i32 2}
!44 = !{!"Ubuntu clang version 18.1.3 (1ubuntu1)"}
!45 = distinct !DISubprogram(name: "main", scope: !18, file: !18, line: 131, type: !46, scopeLine: 131, flags: DIFlagPrototyped, spFlags: DISPFlagDefinition, unit: !2, retainedNodes: !48)
!46 = !DISubroutineType(types: !47)
!47 = !{!36}
!48 = !{}
!49 = !DILocalVariable(name: "limit", scope: !45, file: !18, line: 144, type: !36)
!50 = !DILocation(line: 144, column: 9, scope: !45)
!51 = !DILocation(line: 144, column: 17, scope: !45)
!52 = !DILocation(line: 145, column: 9, scope: !53)
!53 = distinct !DILexicalBlock(scope: !45, file: !18, line: 145, column: 9)
!54 = !DILocation(line: 145, column: 15, scope: !53)
!55 = !DILocation(line: 145, column: 19, scope: !53)
!56 = !DILocation(line: 145, column: 22, scope: !53)
!57 = !DILocation(line: 145, column: 28, scope: !53)
!58 = !DILocation(line: 145, column: 9, scope: !45)
!59 = !DILocation(line: 146, column: 9, scope: !60)
!60 = distinct !DILexicalBlock(scope: !53, file: !18, line: 145, column: 33)
!61 = !DILocalVariable(name: "i", scope: !62, file: !18, line: 148, type: !36)
!62 = distinct !DILexicalBlock(scope: !45, file: !18, line: 148, column: 5)
!63 = !DILocation(line: 148, column: 14, scope: !62)
!64 = !DILocation(line: 148, column: 10, scope: !62)
!65 = !DILocation(line: 148, column: 21, scope: !66)
!66 = distinct !DILexicalBlock(scope: !62, file: !18, line: 148, column: 5)
!67 = !DILocation(line: 148, column: 25, scope: !66)
!68 = !DILocation(line: 148, column: 23, scope: !66)
!69 = !DILocation(line: 148, column: 5, scope: !62)
!70 = !DILocation(line: 149, column: 9, scope: !71)
!71 = distinct !DILexicalBlock(scope: !66, file: !18, line: 148, column: 37)
!72 = !DILocation(line: 150, column: 5, scope: !71)
!73 = !DILocation(line: 148, column: 32, scope: !66)
!74 = !DILocation(line: 148, column: 5, scope: !66)
!75 = distinct !{!75, !69, !76, !77}
!76 = !DILocation(line: 150, column: 5, scope: !62)
!77 = !{!"llvm.loop.mustprogress"}
!78 = !DILocation(line: 151, column: 5, scope: !45)
!79 = !DILocation(line: 189, column: 5, scope: !45)
!80 = !DILocation(line: 190, column: 1, scope: !45)
