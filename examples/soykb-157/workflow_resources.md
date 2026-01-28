# Workflow Profiler Analysis Report: Soykb157

**Generated:** 2026-01-28 22:48:02

## Workflow Overview

| Property | Value |
|----------|-------|
| Domain | genomics |
| Total Tasks | 156 |
| Unique Task Types | 14 |
| Max Parallelism | 100 |
| Critical Path Length | 11 |

## Resource Recommendations

The following resource requests and limits are recommended for each task type:

### Summary Table

| Task Type | CPU Request | CPU Limit | Memory Request | Memory Limit | Confidence |
|-----------|-------------|-----------|----------------|--------------|------------|
| add_replace | 6000m | 8000m | 500Mi | 1Gi | 60% |
| alignment_to_reference | 8000m | 10000m | 20Gi | 24Gi | 60% |
| combine_variants | 6000m | 8000m | 4Gi | 5Gi | 70% |
| dedup | 3000m | 4000m | 2Gi | 4Gi | 60% |
| filtering_indel | 7000m | 9000m | 24Gi | 28Gi | 70% |
| filtering_snp | 6000m | 8000m | 2Gi | 3Gi | 60% |
| genotype_gvcfs | 2000m | 4000m | 64Gi | 70Gi | 40% |
| haplotype_caller | 8000m | 10000m | 4Gi | 6Gi | 70% |
| indel_realign | 6000m | 8000m | 4Gi | 5Gi | 70% |
| merge_gcvf | 6000m | 8000m | 1Gi | 2Gi | 70% |
| realign_target_creator | 7000m | 9000m | 3500Mi | 4Gi | 60% |
| select_variants_indel | 6000m | 8000m | 60Gi | 64Gi | 60% |
| select_variants_snp | 6000m | 8000m | 2Gi | 3Gi | 60% |
| sort_sam | 9500m | 12000m | 64Gi | 70Gi | 30% |

### Detailed Recommendations

#### add_replace

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 500Mi
- **Memory Limit:** 1Gi
- **Confidence:** 60%
- **Rationale:** Profile: 60% CPU, 500MB memory. CPU request = 6000m, limit = 8000m. Memory request = 500Mi, limit = 1Gi. Monitor memory usage based on input file size.

#### alignment_to_reference

- **CPU Request:** 8000m
- **CPU Limit:** 10000m
- **Memory Request:** 20Gi
- **Memory Limit:** 24Gi
- **Confidence:** 60%
- **Rationale:** Based on the profile, CPU usage is 80% and memory usage is 20480MB. I'm setting the CPU request to 8000m and the limit to 10000m to allow for bursts. The memory request is set to 20Gi, and the limit is set to 24Gi to provide a buffer considering the missing details on BWA algorithms and datasets. This is a read-heavy task, so ensure sufficient I/O bandwidth.

#### combine_variants

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 4Gi
- **Memory Limit:** 5Gi
- **Confidence:** 70%
- **Rationale:** Profile: 60% CPU, 4096MB memory. CPU request = 6000m, limit = 8000m. Memory request = 4Gi, limit = 5Gi. Monitor CPU based on number of variants/samples and reference genome complexity. Also, monitor impact of annotation options.

#### dedup

- **CPU Request:** 3000m
- **CPU Limit:** 4000m
- **Memory Request:** 2Gi
- **Memory Limit:** 4Gi
- **Confidence:** 60%
- **Rationale:** Profile shows 30% CPU and 2048MB memory. CPU request is 3000m, limit is 4000m. Memory request is 2Gi, limit is 4Gi. Monitor I/O patterns (sequential vs random).

#### filtering_indel

- **CPU Request:** 7000m
- **CPU Limit:** 9000m
- **Memory Request:** 24Gi
- **Memory Limit:** 28Gi
- **Confidence:** 70%
- **Rationale:** Profile: 70% CPU, 24576MB memory. CPU request = 7000m, limit = 9000m. Memory request = 24Gi, limit = 28Gi. Resource usage depends heavily on tools and parameters used (https://pmc.ncbi.nlm.nih.gov/articles/PMC8862519/). Needs dataset size and filtering parameters. Consider file formats (BAM, CRAM, VCF) for I/O.

**Evidence Sources:**
- https://pmc.ncbi.nlm.nih.gov/articles/PMC8862519/

#### filtering_snp

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 2Gi
- **Memory Limit:** 3Gi
- **Confidence:** 60%
- **Rationale:** Profile: 60% CPU, 2048MB memory. CPU request = 6000m, limit = 8000m. Memory request = 2Gi, limit = 3Gi. Monitor CPU and I/O performance.

#### genotype_gvcfs

- **CPU Request:** 2000m
- **CPU Limit:** 4000m
- **Memory Request:** 64Gi
- **Memory Limit:** 70Gi
- **Confidence:** 40%
- **Rationale:** Profile: 20% CPU, 94304MB memory. CPU request = 2000m, limit = 4000m. Memory request = 64Gi, limit = 70Gi. The initial memory recommendation is very high and conflicting information exists. The NIH HPC documentation suggests increasing memory doesn't improve performance (https://hpc.nih.gov/training/gatk_tutorial/genotype-gvcfs.html), while a GitHub issue suggests memory problems (https://github.com/broadinstitute/gatk/issues/7968). Allocate 64Gi initially, with a 70Gi limit, but actively monitor memory usage and adjust downwards if possible. I/O is balanced.

**Evidence Sources:**
- https://hpc.nih.gov/training/gatk_tutorial/genotype-gvcfs.html
- https://github.com/broadinstitute/gatk/issues/7968

#### haplotype_caller

- **CPU Request:** 8000m
- **CPU Limit:** 10000m
- **Memory Request:** 4Gi
- **Memory Limit:** 6Gi
- **Confidence:** 70%
- **Rationale:** Profile: 80% CPU, 4096MB memory. CPU request = 8000m, limit = 10000m. Memory request = 4Gi, limit = 6Gi. Monitor memory based on genome size and read depth.  Ensure sufficient I/O bandwidth for read-heavy task.

#### indel_realign

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 4Gi
- **Memory Limit:** 5Gi
- **Confidence:** 70%
- **Rationale:** Profile: 60% CPU, 4096MB memory. CPU request = 6000m, limit = 8000m. Memory request = 4Gi, limit = 5Gi. Monitor CPU utilization and I/O based on input/output file sizes.

#### merge_gcvf

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 1Gi
- **Memory Limit:** 2Gi
- **Confidence:** 70%
- **Rationale:** Profile: 60% CPU, 1024MB memory. CPU request = 6000m, limit = 8000m. Memory request = 1Gi, limit = 2Gi. Monitor CPU and memory based on input size and complexity.

#### realign_target_creator

- **CPU Request:** 7000m
- **CPU Limit:** 9000m
- **Memory Request:** 3500Mi
- **Memory Limit:** 4Gi
- **Confidence:** 60%
- **Rationale:** Profile: 70% CPU, 3500MB memory. CPU request = 7000m, limit = 9000m. Memory request = 3500Mi, limit = 4Gi. Monitor memory based on input BAM/VCF and reference genome size.

#### select_variants_indel

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 60Gi
- **Memory Limit:** 64Gi
- **Confidence:** 60%
- **Rationale:** Profile: 60% CPU, 61440MB memory. CPU request = 6000m, limit = 8000m. Memory request = 60Gi, limit = 64Gi. CPU depends heavily on VCF file size and filtering criteria. I/O depends on file sizes and storage speed.

#### select_variants_snp

- **CPU Request:** 6000m
- **CPU Limit:** 8000m
- **Memory Request:** 2Gi
- **Memory Limit:** 3Gi
- **Confidence:** 60%
- **Rationale:** Profile: 60% CPU, 2048MB memory. CPU request = 6000m, limit = 8000m. Memory request = 2Gi, limit = 3Gi. Monitor memory usage, referencing IGV context from UCLA tutorial.

#### sort_sam

- **CPU Request:** 9500m
- **CPU Limit:** 12000m
- **Memory Request:** 64Gi
- **Memory Limit:** 70Gi
- **Confidence:** 30%
- **Rationale:** The profile indicates 95% CPU usage and 65536MB memory. The confidence is low. Given the high resource consumption, the CPU request is set to 9500m and the limit to 12000m to accommodate potential spikes. The memory request is set to 64Gi, and the limit is set to 70Gi. Monitor the actual memory usage closely. The task is balanced I/O.

## Task Profiles

Resource profiles determined through research and analysis:

### add_replace

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 50% |
| Memory | 500 MB | 60% |
| I/O Pattern | balanced | - |

**Analysis:** The AddOrReplaceReadGroups tool processes genomic data in BAM/SAM format. Based on the documentation, it involves reading the input file, modifying read group information, and writing the modified data to an output file. This suggests a balanced I/O pattern. The tool also involves some degree of data manipulation, making it partially CPU-bound. Memory usage is likely moderate, as the tool uses a parameter to control the number of records held in RAM. [https://gatk.broadinstitute.org/hc/en-us/articles/360037226472-AddOrReplaceReadGroups-Picard, https://broadinstitute.github.io/picard/command-line-overview.html, https://mitra.stanford.edu/kundaje/marinovg/oak/programs/gatk-4.1.0.0/gatkdoc/picard_sam_AddOrReplaceReadGroups.html]

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360037226472-AddOrReplaceReadGroups-Picard
- https://broadinstitute.github.io/picard/command-line-overview.html
- https://pmc.ncbi.nlm.nih.gov/articles/PMC8080428/
- https://mitra.stanford.edu/kundaje/marinovg/oak/programs/gatk-4.1.0.0/gatkdoc/picard_sam_AddOrReplaceReadGroups.html

**Warnings:**
- More precise memory requirements based on input file size would be helpful.
- Detailed benchmarks for CPU utilization on different hardware would increase confidence.

### alignment_to_reference

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 80% | 60% |
| Memory | 20480 MB | 70% |
| I/O Pattern | read_heavy | - |

**Analysis:** Based on the evidence, the alignment task (specifically using BWA) is a balanced task. It requires significant memory (20GB or more for optimized versions) and benefits from parallelization, indicating that it is CPU-intensive. The task also involves reading large input files (reference genomes and sequence reads), making it I/O-bound to some extent. The exact balance between CPU, memory, and I/O depends on the specific BWA algorithm, dataset size, and hardware configuration.

**Sources:**
- https://scholarworks.bwise.kr/hanyang/bitstream/2021.sw.hanyang/182525/1/BWA.pdf
- https://synergy.cs.vt.edu/pubs/papers/jing-ccgrid13-bwa.pdf
- https://github.com/etri/bwa-mem-scale
- https://bio-bwa.sourceforge.net/bwa.shtml

**Warnings:**
- Specific details on the exact memory usage and CPU utilization for different BWA algorithms and datasets are missing. Information on the exact I/O read/write ratio would be helpful.

### combine_variants

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 60% |
| Memory | 4096 MB | 70% |
| I/O Pattern | balanced | - |

**Analysis:** The 'combine_variants' task, according to the GATK documentation and examples, involves reading multiple VCF files, processing them, and writing a combined VCF file. This requires a balance between CPU processing and I/O operations. The memory requirements can vary based on the size and number of input files, but a minimum of 2-4GB is suggested by the `-Xmx` examples. The tool also has high-performance computing features suggesting it can effectively use CPU resources.

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360037593911-CombineGVCFs
- https://sites.google.com/a/broadinstitute.org/legacy-gatk-documentation/methods-and-algorithms/53-Combining-variants-from-different-files-into-one

**Warnings:**
- Precise CPU utilization depends on the number of variants and samples being combined, and the complexity of the reference genome. More detailed benchmarking data would be helpful.
- More information about the impact of different annotation options on resource usage would be useful.

### dedup

**Category:** memory_bound

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 30% | 40% |
| Memory | 2048 MB | 70% |
| I/O Pattern | balanced | - |

**Analysis:** MarkDuplicates is primarily memory-bound due to its need to load and process large amounts of sequence data. The FAQ explicitly states that it is memory-intensive and that increasing RAM improves speed [http://broadinstitute.github.io/picard/faq.html]. The tool also performs significant I/O, both reading the input BAM/SAM file and writing the output, as well as using temporary files for sorting [https://gatk.broadinstitute.org/hc/en-us/articles/360037052812-MarkDuplicates-Picard]. CPU utilization is variable, likely influenced by memory access times and I/O wait times, but not a primary bottleneck.

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360037052812-MarkDuplicates-Picard
- http://broadinstitute.github.io/picard/faq.html
- https://gatk.broadinstitute.org/hc/en-us/articles/360037052812-MarkDuplicates-Picard
- https://sites.google.com/a/broadinstitute.org/legacy-gatk-documentation/tutorials/6747-How-to-Mark-duplicates-with-MarkDuplicates-or-MarkDuplicatesWithMateCigar

**Warnings:**
- More information about the exact I/O patterns (sequential vs random, read vs write ratio) would be helpful.
- The optimal amount of memory to allocate depends on the input file size and the number of reads. More data points would be useful to create a predictive model.

### filtering_indel

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 70% | 60% |
| Memory | 24576 MB | 80% |
| I/O Pattern | balanced | - |

**Analysis:** The 'filtering_indel' task involves reading variant files, comparing variants to known sites, applying filters, and writing the filtered output. GATK is a common tool used for this task, and its documentation provides information on memory usage and input/output files. The memory requirements can vary based on dataset size and filtering parameters. While CPU utilization isn't explicitly stated, the complexity of variant filtering implies significant CPU usage.  The I/O pattern is balanced because both reading and writing are important aspects of the task.  However, performance can vary depending on the specific tools and parameters used, as noted in https://pmc.ncbi.nlm.nih.gov/articles/PMC8862519/.

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360035531112--How-to-Filter-variants-either-with-VQSR-or-by-hard-filtering
- https://gatk.broadinstitute.org/hc/en-us/articles/360035531112--How-to-Filter-variants-either-with-VQSR-or-by-hard-filtering

**Warnings:**
- The study at https://pmc.ncbi.nlm.nih.gov/articles/PMC8862519/ indicates varying performance across different pipelines, suggesting that resource usage could depend heavily on the specific tools and parameters used within the 'filtering_indel' task.
- More specific details about the dataset size and the chosen filtering parameters are needed to provide a more precise estimate of resource requirements.
- Information about the specific algorithms used for filtering and their computational complexity would be useful.
- Details on the impact of different file formats (BAM, CRAM, VCF) on I/O performance are missing.

### filtering_snp

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 50% |
| Memory | 2048 MB | 60% |
| I/O Pattern | balanced | - |

**Analysis:** Variant filtration, particularly with GATK, appears to be a balanced task involving significant CPU processing for filtering algorithms and I/O for reading and writing VCF files. Memory requirements can vary, but a minimum of 2GB is suggested, and more is beneficial if available. The specific resource requirements can depend on the size of the VCF file and the complexity of the filtering criteria.

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360041850471-VariantFiltration
- https://qcb.ucla.edu/wp-content/uploads/sites/14/2016/03/IntroductiontoVariantCallsetEvaluationandFilteringTutorialAppendix-LA2016.pdf
- https://qcb.ucla.edu/wp-content/uploads/sites/14/2016/03/IntroductiontoVariantCallsetEvaluationandFilteringTutorialAppendix-LA2016.pdf

**Warnings:**
- Precise CPU utilization metrics are missing.
- More detailed I/O performance data is unavailable.

### genotype_gvcfs

**Category:** memory_bound

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 20% | 50% |
| Memory | 94304 MB | 70% |
| I/O Pattern | balanced | - |

**Analysis:** GenotypeGVCFs is primarily memory-bound because it loads the GenomicsDB into memory, which can cause performance issues if the RAM is insufficient [https://gatk.broadinstitute.org/hc/en-us/community/posts/360063088471-Speeding-up-GenotypeGVCFS-GATK4]. While the tool does read GVCF files and write VCF files, the memory constraints appear to be the limiting factor in performance. The CPU utilization is low due to the single-threaded nature of the tool for certain operations [https://hpc.nih.gov/training/gatk_tutorial/genotype-gvcfs.html].

**Sources:**
- https://hpc.nih.gov/training/gatk_tutorial/genotype-gvcfs.html
- https://github.com/broadinstitute/gatk/issues/7968
- https://gatk.broadinstitute.org/hc/en-us/community/posts/360063088471-Speeding-up-GenotypeGVCFS-GATK4

**Warnings:**
- The NIH HPC documentation [https://hpc.nih.gov/training/gatk_tutorial/genotype-gvcfs.html] states that 'increasing memory didn’t improve performance'. However, the github issue [https://github.com/broadinstitute/gatk/issues/7968] suggests memory issues and the need to allocate a large amount of memory.
- More precise memory requirements for different cohort sizes would be helpful.
- Detailed I/O benchmarks would provide a better understanding of the I/O pattern.
- CPU utilization 20% is low for memory_bound task (expected at least 30%)
- Memory 94304 MB is high for genomics domain (expected at most 64000 MB)

### haplotype_caller

**Category:** CPU_bound

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 80% | 70% |
| Memory | 4096 MB | 80% |
| I/O Pattern | read_heavy | - |

**Analysis:** HaplotypeCaller is a CPU-intensive tool that performs local reassembly of reads to call variants. It reads a BAM file (sequence data) and outputs a VCF/GVCF file (variant calls). The example commands consistently allocate 4GB of memory. GPU acceleration significantly improves performance, indicating that the CPU version is a bottleneck.

**Sources:**
- https://janis.readthedocs.io/en/stable/tools/bioinformatics/gatk4/gatk4haplotypecaller.html
- https://pmc.ncbi.nlm.nih.gov/articles/PMC10230726/
- https://gatk.broadinstitute.org/hc/en-us/articles/9570334998171-HaplotypeCaller
- https://gatk.broadinstitute.org/hc/en-us/articles/360037225632-HaplotypeCaller

**Warnings:**
- More precise memory requirements based on genome size and read depth.
- Detailed I/O characteristics (e.g., number of reads, write size)

### indel_realign

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 60% |
| Memory | 4096 MB | 90% |
| I/O Pattern | balanced | - |

**Analysis:** The IndelRealigner task requires significant memory (4GB), reads multiple input files (BAM, intervals, VCF), and can benefit from multithreading, suggesting it is a balanced task with both CPU and I/O demands. The memory estimate is based on explicit documentation. CPU utilization is inferred from multithreading support.

**Sources:**
- https://sites.google.com/a/broadinstitute.org/legacy-gatk-documentation/tutorials/7156-howto-Perform-local-realignment-around-indels
- https://utexas.atlassian.net/wiki/spaces/bioiteam/pages/47729791/An+introduction+to+GATK+GVA14

**Warnings:**
- Detailed CPU utilization metrics are not provided. More information about the specific algorithms used could help refine the CPU utilization estimate.
- Information about the size of input and output files would improve the I/O pattern assessment.

### merge_gcvf

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 60% |
| Memory | 1024 MB | 70% |
| I/O Pattern | balanced | - |

**Analysis:** CombineGVCFs is a GATK tool used for merging GVCF files. It involves reading multiple GVCFs, merging the variant information, and writing a combined GVCF. The process involves both CPU-intensive merging operations and I/O operations for reading and writing files. Memory usage can be adjusted using Java options. The tool is recommended for smaller sample sizes compared to GenomicsDBImport, suggesting that resource usage can become a bottleneck for larger datasets. [https://gatk.broadinstitute.org/hc/en-us/articles/360037593911-CombineGVCFs]

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360037593911-CombineGVCFs
- https://snakemake-wrappers.readthedocs.io/en/0.75.0/wrappers/gatk/combinegvcfs.html

**Warnings:**
- Exact CPU utilization is not specified.
- Precise memory requirements vary based on input size and complexity.

### realign_target_creator

**Category:** CPU_bound

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 70% | 60% |
| Memory | 3500 MB | 70% |
| I/O Pattern | balanced | - |

**Analysis:** RealignerTargetCreator identifies regions needing realignment by reading BAM, reference and VCF files, and writes an intervals file. It is CPU-bound as performance increases with more threads. The memory requirements are around 3.5GB, according to command line examples. I/O is balanced due to the need to read BAM, reference, and VCF files, and write the intervals file. [https://sites.google.com/a/broadinstitute.org/legacy-gatk-documentation/tutorials/7156-howto-Perform-local-realignment-around-indels, https://gatk.broadinstitute.org/hc/en-us/articles/360038154292-Welcome-to-the-new-home-of-GATK]

**Sources:**
- https://sites.google.com/a/broadinstitute.org/legacy-gatk-documentation/tutorials/7156-howto-Perform-local-realignment-around-indels
- https://gatk.broadinstitute.org/hc/en-us/articles/360038154292-Welcome-to-the-new-home-of-GATK
- https://www.biostars.org/p/19539/

**Warnings:**
- Exact memory requirements depend on the size of the input BAM and VCF files, as well as the reference genome.  More precise estimates would require benchmarking with various input sizes.
- The specific I/O bandwidth is not specified.

### select_variants_indel

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 50% |
| Memory | 61440 MB | 70% |
| I/O Pattern | balanced | - |

**Analysis:** GATK SelectVariants is a tool for filtering and subsetting variant calls from VCF files. The tool requires reading the input VCF file and reference genome, performing filtering operations (which are CPU intensive), and writing the resulting VCF file to disk. The memory requirements are significant, as evidenced by the use of the '-Xmx' option to allocate a large amount of memory to the Java Virtual Machine running the tool. Therefore, the task is considered balanced in terms of resource requirements.

**Sources:**
- https://pmbio.org/module-04-germline/0004/02/02/Germline_SnvIndel_FilteringAnnotationReview/
- https://gatk.broadinstitute.org/hc/en-us/articles/9570332289307-SelectVariants
- https://janis.readthedocs.io/en/translate-docs/tools/bioinformatics/gatk4/gatk4selectvariants.html
- https://pmbio.org/module-04-germline/0004/02/02/Germline_SnvIndel_FilteringAnnotationReview/

**Warnings:**
- The exact CPU utilization depends heavily on the size of the input VCF file, the complexity of the filtering criteria, and the hardware being used.
- The I/O bandwidth requirements depend on the size of the input and output files and the speed of the storage system.

### select_variants_snp

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 60% | 60% |
| Memory | 2048 MB | 50% |
| I/O Pattern | balanced | - |

**Analysis:** The SelectVariants tool is part of GATK and is used for selecting variants from a VCF file based on various criteria. It reads a VCF file, performs filtering and selection operations, and writes the selected variants to a new VCF file. This involves both I/O and CPU usage. Memory requirements are moderate but can increase depending on the size of the VCF file and the complexity of the selection criteria.  The tool seems balanced in its resource usage. The UCLA tutorial gives some memory context, but this is not specific to SelectVariants.

**Sources:**
- https://gatk.broadinstitute.org/hc/en-us/articles/360037055952-SelectVariants
- https://gatk.broadinstitute.org/hc/en-us/articles/13832694334235-SelectVariants
- https://gatk.broadinstitute.org/hc/en-us/articles/9570332289307-SelectVariants
- https://qcb.ucla.edu/wp-content/uploads/sites/14/2016/03/IntroductiontoVariantCallsetEvaluationandFilteringTutorialAppendix-LA2016.pdf

**Warnings:**
- Specific memory requirements are not explicitly defined in the GATK documentation, but the UCLA tutorial provides some context for IGV.
- Information on the exact algorithms used for variant selection and their computational complexity is missing.

### sort_sam

**Category:** balanced

| Metric | Value | Confidence |
|--------|-------|------------|
| CPU Utilization | 95% | 50% |
| Memory | 65536 MB | 50% |
| I/O Pattern | balanced | - |

**Analysis:** SortSam is CPU-bound because it utilizes a single core at nearly 100%. It is memory-bound because performance increases with more RAM. It is I/O bound because it spills to disk. Therefore, it is a balanced task. [https://www.istc-cc.cmu.edu/publications/papers/2013/EECS-2013-207.pdf, http://broadinstitute.github.io/picard/faq.html]

**Sources:**
- https://www.istc-cc.cmu.edu/publications/papers/2013/EECS-2013-207.pdf
- https://www.istc-cc.cmu.edu/publications/papers/2013/EECS-2013-207.pdf
- http://broadinstitute.github.io/picard/faq.html

**Warnings:**
- More precise information about the exact memory usage patterns and I/O bandwidth requirements for different input sizes and sorting parameters would be beneficial.
- CPU utilization 95% is high for balanced task (expected at most 80%)
- Memory 65536 MB is high for genomics domain (expected at most 64000 MB)

## Workflow Resource Summary

- **Total CPU at Peak:** Assuming max parallelism of 100, and conservatively assuming that all task types can run concurrently at the request level: (8 + 9.5 + 3 + 6 + 7 + 6 + 8 + 6 + 2 + 6 + 6 + 6 + 6 + 7) * 7.14 = 607.14 cores. But we also need to account for tasks running concurrently. However, we can safely say that 607 cores is a high upper bound.
- **Total Memory at Peak:** Assuming max parallelism of 100, and conservatively assuming that all task types can run concurrently at the request level: (20 + 64 + 2 + 0.5 + 3.5 + 4 + 4 + 1 + 64 + 4 + 2 + 2 + 60 + 24) * 7.14 = 1762.26 GiB. However, we can safely say that 1762 GiB is a high upper bound.  Given that many tasks have lower confidence, we should monitor memory consumption closely.
- **Notes:** The memory estimates for sort_sam and genotype_gvcfs are quite high and have low confidence. Monitoring these tasks is crucial. The total CPU/memory at peak are overestimates, but serve as initial bounds. Consider co-location opportunities for tasks with low CPU usage to improve efficiency.

**Potential Bottlenecks:**
- sort_sam
- genotype_gvcfs
- alignment_to_reference
- filtering_indel

## Important Notes

- Resource recommendations are estimates based on available information.
- Actual resource usage may vary depending on input data size and cluster configuration.
- Low confidence recommendations should be validated through profiling.
- Memory limits should include headroom for data loading and temporary buffers.

## Analysis Trace

<details>
<summary>Click to expand reasoning trace</summary>

```
[2026-01-28T22:39:10.072132] ingest: {'workflow': 'Soykb157', 'tasks_found': 156, 'unique_types': 14, 'materials_found': 1}
[2026-01-28T22:39:23.502145] describe: {'domain': 'genomics', 'workflow_purpose': 'This workflow performs variant calling on genomic data, starting from raw reads and ending with filtered SNP and indel variant callsets.', 'task_descriptions_count': 14, 'pipeline_stages': 5, 'signatures_extracted': 14}
[2026-01-28T22:39:23.504655] analyze: {'total_tasks': 156, 'unique_types': 14, 'max_parallelism': 100, 'critical_path': 11, 'kb_matches': 0, 'domain': 'genomics'}
[2026-01-28T22:39:23.504882] plan: {'tasks_needing_research': ['alignment_to_reference', 'sort_sam', 'dedup', 'add_replace', 'realign_target_creator', 'indel_realign', 'haplotype_caller', 'merge_gcvf', 'genotype_gvcfs', 'combine_variants', 'select_variants_snp', 'filtering_snp', 'select_variants_indel', 'filtering_indel'], 'questions_created': 42, 'materials_available': 1}
[2026-01-28T22:44:21.027316] gather: {'evidence_count': 84, 'tasks_with_evidence': 14}
[2026-01-28T22:45:46.004519] synthesize: {'profiles_created': 14, 'claims_created': 28}
[2026-01-28T22:47:43.289390] verify: {'profiles_verified': 14, 'issues_found': 0}
[2026-01-28T22:48:02.399311] decide: {'recommendations_made': 14, 'workflow_summary': {'total_cpu_at_peak': 'Assuming max parallelism of 100, and conservatively assuming that all task types can run concurrently at the request level: (8 + 9.5 + 3 + 6 + 7 + 6 + 8 + 6 + 2 + 6 + 6 + 6 + 6 + 7) * 7.14 = 607.14 cores. But we also need to account for tasks running concurrently. However, we can safely say that 607 cores is a high upper bound.', 'total_memory_at_peak': 'Assuming max parallelism of 100, and conservatively assuming that all task types can run concurrently at the request level: (20 + 64 + 2 + 0.5 + 3.5 + 4 + 4 + 1 + 64 + 4 + 2 + 2 + 60 + 24) * 7.14 = 1762.26 GiB. However, we can safely say that 1762 GiB is a high upper bound.  Given that many tasks have lower confidence, we should monitor memory consumption closely.', 'resource_efficiency_notes': 'The memory estimates for sort_sam and genotype_gvcfs are quite high and have low confidence. Monitoring these tasks is crucial. The total CPU/memory at peak are overestimates, but serve as initial bounds. Consider co-location opportunities for tasks with low CPU usage to improve efficiency.', 'key_bottlenecks': ['sort_sam', 'genotype_gvcfs', 'alignment_to_reference', 'filtering_indel']}}
```

</details>
