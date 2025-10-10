"""
Category Analysis Router

Provides endpoints that mirror the Java app's DuckDBImportService SQL queries.
These endpoints return data in the same structure as the Java app's internal model.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any, Optional
from services.db_service import db_service

router = APIRouter(prefix="/category-analysis", tags=["Category Analysis"])


@router.get("/sets")
def get_category_analysis_sets():
    """
    Get all category analysis result sets.

    Mirrors Java query from DuckDBImportService.java line 1082-1084:
    SELECT id, name, bmdResultId FROM categoryAnalysisResultsSets
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        query = """
        SELECT id, name, bmdResultId
        FROM categoryAnalysisResultsSets
        ORDER BY id
        """

        result = db_service.conn.execute(query).fetchall()
        columns = [desc[0] for desc in db_service.conn.description]

        sets = []
        for row in result:
            set_dict = {}
            for i, col in enumerate(columns):
                set_dict[col] = row[i]
            sets.append(set_dict)

        return {
            "category_analysis_sets": sets,
            "count": len(sets)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch category analysis sets: {str(e)}")


@router.get("/sets/{set_id}")
def get_category_analysis_set(set_id: int):
    """
    Get a single category analysis result set with metadata.

    Mirrors Java query structure.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        query = """
        SELECT id, name, bmdResultId
        FROM categoryAnalysisResultsSets
        WHERE id = ?
        """

        result = db_service.conn.execute(query, [set_id]).fetchone()

        if not result:
            raise HTTPException(404, f"Category analysis set {set_id} not found")

        columns = [desc[0] for desc in db_service.conn.description]
        set_dict = {}
        for i, col in enumerate(columns):
            set_dict[col] = result[i]

        return set_dict

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to fetch category analysis set: {str(e)}")


@router.get("/sets/{set_id}/results")
def get_category_results(set_id: int):
    """
    Get all category results for a specific analysis set.

    Mirrors Java query from DuckDBImportService.java line 1130-1145.
    Returns all fields needed for the Functional Classifications table view.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        # EXACT same query as main endpoint
        query = """
        SELECT
            car.id,
            car.categoryAnalysisResultsId,
            car.categoryIdentifierId,
            ci.title as categoryDescription,
            ci.modelType as categoryIdName,
            ci.goLevel as gotermLevel,
            car.geneAllCount,
            car.geneAllCountFromExperiment,
            car.geneCountSignificantANOVA,
            car.percentage,
            car.genesThatPassedAllFilters,
            car.genesWithBMDLessEqualHighDose,
            car.genesWithBMDpValueGreaterEqualValue,
            car.genesWithBMDRsquaredValueGreaterEqualValue,
            car.genesWithBMDBMDLRatioBelowValue,
            car.genesWithBMDUBMDLRatioBelowValue,
            car.genesWithBMDUBMDRatioBelowValue,
            car.genesWithNFoldBelowLowPostiveDoseValue,
            car.genesWithFoldChangeAboveValue,
            car.genesWithPrefilterPValueAboveValue,
            car.genesWithPrefilterAdjustedPValueAboveValue,
            car.genesNotStepFunction,
            car.genesNotStepFunctionWithBMDLower,
            car.genesNotAdverseDirection,
            car.genesWithConflictingProbeSets,
            car.bmdMean,
            car.bmdMedian,
            car.bmdMinimum,
            car.bmdSD,
            car.bmdWMean,
            car.bmdWSD,
            car.bmdlMean,
            car.bmdlMedian,
            car.bmdlMinimum,
            car.bmdlSD,
            car.bmdlWMean,
            car.bmdlWSD,
            car.bmduMean,
            car.bmduMedian,
            car.bmduMinimum,
            car.bmduSD,
            car.bmduWMean,
            car.bmduWSD
        FROM categoryAnalysisResults car
        LEFT JOIN categoryIdentifiers ci ON car.categoryIdentifierId = ci.id
        WHERE car.categoryAnalysisResultsId = ?
        ORDER BY car.bmdMedian ASC
        """
        # Note: Removed LIMIT for production use - returns all results
        result = db_service.conn.execute(query, [set_id]).fetchall()
        columns = [desc[0] for desc in db_service.conn.description]

        rows = []
        for row in result:
            row_dict = {}
            for i, col in enumerate(columns):
                value = row[i]
                # Convert NaN/Inf to None for JSON compliance
                if isinstance(value, float):
                    import math
                    if math.isnan(value) or math.isinf(value):
                        value = None
                row_dict[col] = value
            rows.append(row_dict)

        return {
            "category_analysis_set_id": set_id,
            "results": rows,
            "count": len(rows)
        }
    except Exception as e:
        import traceback
        raise HTTPException(500, f"Failed to fetch category results: {str(e)}")


@router.get("/sets/{set_id}/full")
def get_category_analysis_full(set_id: int):
    """
    Get complete category analysis set with all results.

    This is the "Java model" - returns the full structure that mirrors
    the Java CategoryAnalysisResults object.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        # Get the set metadata
        set_data = get_category_analysis_set(set_id)

        # Get all results
        results_data = get_category_results(set_id)

        # Combine into single structure (mirrors Java CategoryAnalysisResults)
        return {
            "id": set_data["id"],
            "name": set_data["name"],
            "bmdResultId": set_data["bmdResultId"],
            "categoryResults": results_data["results"],
            "count": results_data["count"]
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Failed to fetch full category analysis: {str(e)}")


@router.get("/identifiers")
def get_category_identifiers(limit: int = 100):
    """
    Get category identifiers (GO terms, pathways, gene sets).

    Useful for understanding what categories are available.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        query = """
        SELECT id, title as categoryDescription, modelType as categoryIdName, goLevel as gotermLevel
        FROM categoryIdentifiers
        LIMIT ?
        """

        result = db_service.conn.execute(query, [limit]).fetchall()
        columns = [desc[0] for desc in db_service.conn.description]

        identifiers = []
        for row in result:
            id_dict = {}
            for i, col in enumerate(columns):
                id_dict[col] = row[i]
            identifiers.append(id_dict)

        return {
            "identifiers": identifiers,
            "count": len(identifiers)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch category identifiers: {str(e)}")


@router.get("/results/{result_id}/gene-bmd-values")
def get_category_gene_bmd_values(result_id: int):
    """
    Get per-gene BMD values for a specific category result.

    Mimics Java: CategoryAnalysisResult.getBMDList()
    For each gene in the category, returns the average BMD across all its probes.
    Used for violin plots showing BMD distribution within a category.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        # Query mirrors Java logic: for each referenceGene, average BMD across probes
        query = """
        WITH gene_bmd_values AS (
            SELECT
                rgpsr.id as refGeneProbeStatId,
                rgpsr.referenceGeneId,
                rg.geneSymbol,
                AVG(sr.BMD) as avgBMD,
                AVG(sr.BMDL) as avgBMDL,
                AVG(sr.BMDU) as avgBMDU
            FROM referenceGeneProbeStatResults rgpsr
            JOIN refGeneProbeStat_probeStat_join jt ON jt.refGeneProbeStatResultId = rgpsr.id
            JOIN probeStatResults psr ON psr.id = jt.probeStatResultId
            JOIN statResults sr ON sr.id = psr.bestStatResultId
            LEFT JOIN referenceGenes rg ON rg.id = rgpsr.referenceGeneId
            WHERE rgpsr.categoryAnalysisResultId = ?
                AND sr.BMD IS NOT NULL
            GROUP BY rgpsr.id, rgpsr.referenceGeneId, rg.geneSymbol
        )
        SELECT * FROM gene_bmd_values
        ORDER BY avgBMD
        """

        result = db_service.conn.execute(query, [result_id]).fetchall()
        columns = [desc[0] for desc in db_service.conn.description]

        genes = []
        for row in result:
            gene_dict = {}
            for i, col in enumerate(columns):
                gene_dict[col] = row[i]
            genes.append(gene_dict)

        return {
            "category_result_id": result_id,
            "genes": genes,
            "count": len(genes)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch gene BMD values: {str(e)}")


@router.get("/sets/{set_id}/model-distribution")
def get_model_distribution(set_id: int):
    """
    Get distribution of best model types across all genes in a category analysis set.

    Mimics Java: CategoryAnalysisDataVisualizationView.getBMDStatResultCountsFromCatAnalysis()
    Returns counts of each model type (Hill, Power, Polynomial, etc.) used as best model.
    Used for pie chart visualization.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        # Get unique probes across all categories in this set
        query = """
        SELECT
            sr.modelType,
            COUNT(DISTINCT psr.id) as count
        FROM categoryAnalysisResults car
        JOIN referenceGeneProbeStatResults rgpsr ON rgpsr.categoryAnalysisResultId = car.id
        JOIN refGeneProbeStat_probeStat_join jt ON jt.refGeneProbeStatResultId = rgpsr.id
        JOIN probeStatResults psr ON psr.id = jt.probeStatResultId
        JOIN statResults sr ON sr.id = psr.bestStatResultId
        WHERE car.categoryAnalysisResultsId = ?
            AND sr.modelType IS NOT NULL
        GROUP BY sr.modelType
        ORDER BY count DESC
        """

        result = db_service.conn.execute(query, [set_id]).fetchall()
        columns = [desc[0] for desc in db_service.conn.description]

        models = []
        for row in result:
            model_dict = {}
            for i, col in enumerate(columns):
                model_dict[col] = row[i]
            models.append(model_dict)

        return {
            "category_analysis_set_id": set_id,
            "models": models,
            "total_count": sum(m["count"] for m in models)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch model distribution: {str(e)}")


@router.get("/results/{result_id}/gene-list")
def get_category_gene_list(result_id: int):
    """
    Get list of gene symbols for a specific category result.

    Used for Venn diagram to show gene overlap between categories.
    """
    if not db_service.conn:
        raise HTTPException(400, "No database connection. Connect to a project first.")

    try:
        query = """
        SELECT DISTINCT rg.geneSymbol, rg.id as geneId
        FROM referenceGeneProbeStatResults rgpsr
        LEFT JOIN referenceGenes rg ON rg.id = rgpsr.referenceGeneId
        WHERE rgpsr.categoryAnalysisResultId = ?
            AND rg.geneSymbol IS NOT NULL
        ORDER BY rg.geneSymbol
        """

        result = db_service.conn.execute(query, [result_id]).fetchall()
        columns = [desc[0] for desc in db_service.conn.description]

        genes = []
        for row in result:
            gene_dict = {}
            for i, col in enumerate(columns):
                gene_dict[col] = row[i]
            genes.append(gene_dict)

        return {
            "category_result_id": result_id,
            "genes": genes,
            "count": len(genes)
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to fetch gene list: {str(e)}")
