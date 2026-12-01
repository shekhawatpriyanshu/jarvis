import win32com.client
import pythoncom
import random
import logging
import asyncio
import json
from livekit.agents import function_tool

logger = logging.getLogger(__name__)


def _get_active_excel():
    """Helper to attach to the running Excel instance or create a new one.
    FIX: CoUninitialize is now called in a finally block inside each tool's sync task.
    """
    try:
        pythoncom.CoInitialize()
        try:
            excel = win32com.client.GetActiveObject("Excel.Application")
        except Exception:
            try:
                excel = win32com.client.Dispatch("Excel.Application")
                excel.Visible = True
                excel.Workbooks.Add()
                return excel
            except Exception as create_err:
                logger.error(f"Failed to create Excel instance: {create_err}")
                return None
        if excel.Workbooks.Count == 0:
            excel.Workbooks.Add()
        return excel
    except Exception as e:
        logger.error(f"Excel connection error: {e}")
        return None


def _get_excel_context_sync() -> str:
    try:
        excel = _get_active_excel()
        if not excel:
            return "❌ No active Excel window found. Please open Excel first."
        try:
            wb = excel.ActiveWorkbook
            if not wb:
                return "❌ Excel is open but no workbook is active."
            sheet = excel.ActiveSheet
            selection = excel.Selection
            try:
                address = selection.Address
                value = selection.Value if selection.Count == 1 else f"{selection.Count} cells selected"
            except:
                address = "Unknown"
                value = "Unknown"
            return (
                f"📊 **Excel Context**\n"
                f"📂 Workbook: {wb.Name}\n"
                f"📑 Sheet: {sheet.Name}\n"
                f"📍 Selection: {address}\n"
                f"📝 Content: {value}"
            )
        except Exception as e:
            return f"❌ Error reading Excel context: {str(e)}"
    finally:
        # FIX: Always uninitialize COM to prevent memory leak
        try:
            pythoncom.CoUninitialize()
        except:
            pass


@function_tool
async def get_excel_context() -> str:
    """Gets information about the currently active Excel window (Workbook, Sheet, Cell Address, and Value)."""
    return await asyncio.to_thread(_get_excel_context_sync)


def _find_next_empty_column(sheet, row_index=1):
    col = 1
    while sheet.Cells(row_index, col).Value is not None:
        col += 1
    return col


def _excel_write_sync(data_type: str, content: str = "", count: int = 5, start_location: str = "active_cell") -> str:
    try:
        excel = _get_active_excel()
        if not excel:
            return "❌ No active Excel window found."
        try:
            sheet = excel.ActiveSheet
            if start_location == 'new_column':
                start_col = _find_next_empty_column(sheet, 1)
                start_row = 2
                start_cell = sheet.Cells(start_row, start_col)
            else:
                start_cell = excel.ActiveCell
                start_row = start_cell.Row
                start_col = start_cell.Column

            if data_type == 'text':
                items = content.replace('\n', ',').split(',')
                for i, item in enumerate(items):
                    sheet.Cells(start_row + i, start_col).Value = item.strip()
                return f"✅ Written {len(items)} items starting at {start_cell.Address}"
            elif data_type == 'random_numbers':
                for i in range(count):
                    sheet.Cells(start_row + i, start_col).Value = random.randint(1, 100)
                return f"✅ Written {count} random numbers starting at {start_cell.Address}"
            elif data_type == 'random_names':
                names = ["Vikas", "Myra", "Rahul", "Priya", "Amit", "Sneha", "Rohan", "Anjali", "David", "Sarah"]
                for i in range(count):
                    sheet.Cells(start_row + i, start_col).Value = random.choice(names)
                return f"✅ Written {count} random names starting at {start_cell.Address}"
            elif data_type == 'formula':
                start_cell.Formula = content
                return f"✅ Applied formula '{content}' to {start_cell.Address}"
            return "❌ Unknown data type."
        except Exception as e:
            return f"❌ Error writing to Excel: {str(e)}"
    finally:
        try:
            pythoncom.CoUninitialize()
        except:
            pass


@function_tool
async def excel_write_data(mode: str, content: str = "", count: int = 5, start_location: str = "active_cell") -> str:
    """
    Writes data to the active Excel sheet.
    mode: 'text', 'random_numbers', 'random_names', 'formula'
    start_location: 'active_cell' or 'new_column'
    """
    return await asyncio.to_thread(_excel_write_sync, mode, content, count, start_location)


def _excel_add_columns_sync(columns_json: str, count: int = 10) -> str:
    try:
        excel = _get_active_excel()
        if not excel:
            return "❌ No active Excel window found."
        try:
            sheet = excel.ActiveSheet
            start_col = _find_next_empty_column(sheet, 1)
            try:
                columns = json.loads(columns_json)
            except:
                return "❌ Invalid JSON format for columns."
            report = []
            names_pool = ["Vikas", "Myra", "Rahul", "Priya", "Amit", "Sneha", "Rohan", "Anjali", "David", "Sarah"]
            for idx, col_def in enumerate(columns):
                current_col = start_col + idx
                header = col_def.get("header", f"Column {current_col}")
                dtype = col_def.get("type", "text")
                sheet.Cells(1, current_col).Value = header
                sheet.Cells(1, current_col).Font.Bold = True
                if dtype == 'random_names':
                    for i in range(count):
                        sheet.Cells(2 + i, current_col).Value = random.choice(names_pool)
                elif dtype == 'random_numbers':
                    for i in range(count):
                        sheet.Cells(2 + i, current_col).Value = random.randint(1, 100)
                elif dtype == 'text':
                    val = col_def.get("value", "")
                    sheet.Cells(2, current_col).Value = val
                report.append(f"Added '{header}' ({dtype})")
            return f"✅ Successfully added {len(columns)} columns starting at column {start_col}: {', '.join(report)}"
        except Exception as e:
            return f"❌ Error adding columns: {str(e)}"
    finally:
        try:
            pythoncom.CoUninitialize()
        except:
            pass


@function_tool
async def excel_add_multiple_columns(columns_json: str, count: int = 10) -> str:
    """
    Adds multiple columns with data at once.
    columns_json: '[{"header": "Name", "type": "random_names"}, {"header": "Age", "type": "random_numbers"}]'
    count: Number of data rows to generate (default 10)
    """
    return await asyncio.to_thread(_excel_add_columns_sync, columns_json, count)


def _excel_manage_sync(action: str, target: str = "") -> str:
    try:
        excel = _get_active_excel()
        if not excel:
            return "❌ No active Excel window found."
        try:
            sheet = excel.ActiveSheet
            selection = excel.Selection
            action_map = {
                "add_column": lambda: (selection.EntireColumn.Insert(), "✅ New column inserted."),
                "add_row": lambda: (selection.EntireRow.Insert(), "✅ New row inserted."),
                "delete_column": lambda: (selection.EntireColumn.Delete(), "✅ Selected column(s) deleted."),
                "delete_row": lambda: (selection.EntireRow.Delete(), "✅ Selected row(s) deleted."),
                "clear_selection": lambda: (selection.ClearContents(), "✅ Selected content cleared."),
            }
            if action in action_map:
                _, msg = action_map[action]()
                return msg
            elif action == "rename_sheet":
                if target:
                    sheet.Name = target
                    return f"✅ Sheet renamed to '{target}'."
                return "❌ Please provide a new name for the sheet."
            elif action == "calculate_sum":
                if selection.Cells.Count > 1:
                    result = excel.WorksheetFunction.Sum(selection)
                    last_row = selection.Row + selection.Rows.Count
                    col = selection.Column
                    sheet.Cells(last_row, col).Value = result
                    sheet.Cells(last_row, col).Font.Bold = True
                    return f"✅ Sum ({result}) calculated and added below selection."
                return "❌ Please select a range of cells to sum."
            elif action == "calculate_average":
                if selection.Cells.Count > 1:
                    result = excel.WorksheetFunction.Average(selection)
                    last_row = selection.Row + selection.Rows.Count
                    col = selection.Column
                    sheet.Cells(last_row, col).Value = result
                    return f"✅ Average ({result:.2f}) calculated and added below selection."
                return "❌ Please select a range of cells to average."
            return f"❌ Unknown action: {action}"
        except Exception as e:
            return f"❌ Error managing Excel: {str(e)}"
    finally:
        try:
            pythoncom.CoUninitialize()
        except:
            pass


@function_tool
async def excel_control(action: str, target: str = "") -> str:
    """
    Controls Excel structure and performs calculations.
    action: add_column, add_row, delete_column, delete_row, clear_selection, rename_sheet, calculate_sum, calculate_average
    target: Additional param (e.g. new sheet name for rename_sheet)
    """
    return await asyncio.to_thread(_excel_manage_sync, action, target)