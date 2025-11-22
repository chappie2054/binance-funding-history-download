#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
币安资金费率数据下载器 - 一键启动脚本
"""

import subprocess
import sys
import os
import argparse

def check_requirements():
    """检查是否安装了必要的依赖"""
    try:
        import requests
        print("✓ requests 已安装")
        return True
    except ImportError:
        print("✗ 缺少依赖包，正在安装...")
        return False

def install_requirements():
    """安装依赖包"""
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'requests'])
        print("依赖包安装完成")
        return True
    except subprocess.CalledProcessError:
        print("依赖包安装失败，请手动安装: pip install requests")
        return False

def main():
    """主函数"""
    # 解析命令行参数
    parser = argparse.ArgumentParser(description='币安资金费率数据下载器')
    parser.add_argument('--all-status', action='store_true', 
                       help='下载所有状态的品种（包括非TRADING状态）')
    args = parser.parse_args()
    
    print("🚀 启动币安资金费率下载器...")
    
    # 检查依赖
    if not check_requirements():
        if not install_requirements():
            sys.exit(1)
    
    # 运行主程序
    try:
        from binance_funding_rate_downloader import BinanceFundingRateDownloader
        
        downloader = BinanceFundingRateDownloader(max_workers=15)
        downloader.download_all(include_all_status=args.all_status)
        
    except Exception as e:
        print(f"程序运行出错: {e}")
        print("请尝试运行: python binance_funding_rate_downloader.py")
        sys.exit(1)

if __name__ == "__main__":
    main()