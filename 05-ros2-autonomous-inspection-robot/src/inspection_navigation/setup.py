from setuptools import find_packages, setup

package_name = 'inspection_navigation'

setup(
    name=package_name,
    version='1.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Mohamed Amine Akkouche',
    maintainer_email='maintainer@example.invalid',
    description='Own navigation stack for the inspection robot (simulation project).',
    license='MIT',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'localizer = inspection_navigation.localizer_node:main',
            'navigator = inspection_navigation.navigator_node:main',
            'mission = inspection_navigation.mission_node:main',
            'metrics = inspection_navigation.metrics_node:main',
            'teleop_baseline = inspection_navigation.teleop_baseline_node:main',
        ],
    },
)
